// Package store keeps bookings, booked seats and the event outbox in
// PostgreSQL (database "bookings", ARCHITECTURE.md §2.5).
package store

import (
	"context"
	_ "embed"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
)

//go:embed schema.sql
var schema string

// PostgreSQL error codes we react to.
const (
	uniqueViolation      = "23505" // a UNIQUE constraint was broken
	invalidTextRepresent = "22P02" // e.g. "abc" given where a uuid is expected
)

// Booking statuses (§2.6).
const (
	StatusPending   = "PENDING"
	StatusConfirmed = "CONFIRMED"
	StatusFailed    = "FAILED"
)

var (
	// ErrSeatTaken means another booking already has one of the seats.
	ErrSeatTaken = errors.New("seat already booked")
	// ErrNotFound means no booking matched.
	ErrNotFound = errors.New("booking not found")
)

// Booking is one row of the bookings table plus its seats.
type Booking struct {
	ID           string
	UserID       string
	ShowID       string
	MovieID      string
	MovieTitle   string
	ShowStartsAt time.Time
	Seats        []string // empty for FAILED bookings: their seat rows are deleted
	SeatCount    int
	AmountCents  int64
	Currency     string
	Status       string
	PaymentID    string // "" until a payment answered
	CreatedAt    time.Time
	UpdatedAt    time.Time
}

// OutboxMessage is one event waiting in (or sent from) the outbox.
type OutboxMessage struct {
	ID         string // the event's eventId
	RoutingKey string
	Payload    []byte // the event JSON, published as is
}

// Postgres stores bookings through a connection pool.
type Postgres struct {
	pool *pgxpool.Pool
}

// New wraps an open pool.
func New(pool *pgxpool.Pool) *Postgres {
	return &Postgres{pool: pool}
}

// EnsureSchema creates the tables and indexes if they do not exist yet.
func (p *Postgres) EnsureSchema(ctx context.Context) error {
	_, err := p.pool.Exec(ctx, schema)
	return err
}

// Ping checks that the database answers (used by /readyz).
func (p *Postgres) Ping(ctx context.Context) error {
	return p.pool.Ping(ctx)
}

// CreatePending inserts a PENDING booking and one booking_seats row per seat
// in one transaction. If any seat is already booked the whole transaction is
// rolled back and ErrSeatTaken is returned.
func (p *Postgres) CreatePending(ctx context.Context, b Booking) (Booking, error) {
	tx, err := p.pool.Begin(ctx)
	if err != nil {
		return Booking{}, err
	}
	defer tx.Rollback(ctx) // no-op after Commit

	b.Status = StatusPending
	b.SeatCount = len(b.Seats)
	err = tx.QueryRow(ctx,
		`INSERT INTO bookings (user_id, show_id, movie_id, movie_title, show_starts_at,
		                       seat_count, amount_cents, currency, status)
		 VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
		 RETURNING id::text, created_at, updated_at`,
		b.UserID, b.ShowID, b.MovieID, b.MovieTitle, b.ShowStartsAt,
		b.SeatCount, b.AmountCents, b.Currency, b.Status,
	).Scan(&b.ID, &b.CreatedAt, &b.UpdatedAt)
	if err != nil {
		return Booking{}, err
	}

	for _, seat := range b.Seats {
		_, err = tx.Exec(ctx,
			`INSERT INTO booking_seats (booking_id, show_id, seat_id) VALUES ($1, $2, $3)`,
			b.ID, b.ShowID, seat)
		var pgErr *pgconn.PgError
		if errors.As(err, &pgErr) && pgErr.Code == uniqueViolation {
			return Booking{}, ErrSeatTaken
		}
		if err != nil {
			return Booking{}, err
		}
	}

	if err := tx.Commit(ctx); err != nil {
		return Booking{}, err
	}
	return b, nil
}

// Confirm marks a PENDING booking CONFIRMED with its payment id and writes the
// event to the outbox, in one transaction: either both happen or neither (ADR-038).
func (p *Postgres) Confirm(ctx context.Context, bookingID, paymentID string, msg OutboxMessage) error {
	tx, err := p.pool.Begin(ctx)
	if err != nil {
		return err
	}
	defer tx.Rollback(ctx)

	tag, err := tx.Exec(ctx,
		`UPDATE bookings SET status = $2, payment_id = $3, updated_at = now()
		 WHERE id = $1 AND status = $4`,
		bookingID, StatusConfirmed, paymentID, StatusPending)
	if err != nil {
		return err
	}
	if tag.RowsAffected() != 1 {
		return ErrNotFound // not found, or no longer PENDING
	}
	_, err = tx.Exec(ctx,
		`INSERT INTO outbox (id, routing_key, payload) VALUES ($1, $2, $3)`,
		msg.ID, msg.RoutingKey, string(msg.Payload))
	if err != nil {
		return err
	}
	return tx.Commit(ctx)
}

// Fail marks a PENDING booking FAILED and deletes its seat rows, so the seats
// can be booked again (§2.6). paymentID is "" when payment-svc never answered.
func (p *Postgres) Fail(ctx context.Context, bookingID, paymentID string) error {
	tx, err := p.pool.Begin(ctx)
	if err != nil {
		return err
	}
	defer tx.Rollback(ctx)

	_, err = tx.Exec(ctx,
		`UPDATE bookings SET status = $2, payment_id = NULLIF($3, ''), updated_at = now()
		 WHERE id = $1 AND status = $4`,
		bookingID, StatusFailed, paymentID, StatusPending)
	if err != nil {
		return err
	}
	if _, err = tx.Exec(ctx, `DELETE FROM booking_seats WHERE booking_id = $1`, bookingID); err != nil {
		return err
	}
	return tx.Commit(ctx)
}

// selectBooking reads a booking with its seats as an array. Seats are sorted
// by row letter, then number ("A2" before "A10"): same row letter → shorter
// text first → then alphabetical.
const selectBooking = `
SELECT b.id::text, b.user_id::text, b.show_id, b.movie_id, b.movie_title, b.show_starts_at,
       COALESCE((SELECT array_agg(s.seat_id ORDER BY left(s.seat_id, 1), length(s.seat_id), s.seat_id)
                 FROM booking_seats s WHERE s.booking_id = b.id), '{}'),
       b.seat_count, b.amount_cents, b.currency, b.status, COALESCE(b.payment_id, ''),
       b.created_at, b.updated_at
FROM bookings b `

func scanBooking(row pgx.Row) (Booking, error) {
	var b Booking
	err := row.Scan(&b.ID, &b.UserID, &b.ShowID, &b.MovieID, &b.MovieTitle, &b.ShowStartsAt,
		&b.Seats, &b.SeatCount, &b.AmountCents, &b.Currency, &b.Status, &b.PaymentID,
		&b.CreatedAt, &b.UpdatedAt)
	return b, err
}

// BookingByID returns one booking. An id that is not a valid uuid is simply not found.
func (p *Postgres) BookingByID(ctx context.Context, id string) (Booking, error) {
	b, err := scanBooking(p.pool.QueryRow(ctx, selectBooking+`WHERE b.id = $1`, id))
	var pgErr *pgconn.PgError
	if errors.Is(err, pgx.ErrNoRows) || (errors.As(err, &pgErr) && pgErr.Code == invalidTextRepresent) {
		return Booking{}, ErrNotFound
	}
	if err != nil {
		return Booking{}, err
	}
	return b, nil
}

// BookingsByUser returns the user's bookings, newest first.
func (p *Postgres) BookingsByUser(ctx context.Context, userID string) ([]Booking, error) {
	rows, err := p.pool.Query(ctx, selectBooking+`WHERE b.user_id = $1 ORDER BY b.created_at DESC`, userID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	bookings := []Booking{} // [] not null in JSON when there are none
	for rows.Next() {
		b, err := scanBooking(rows)
		if err != nil {
			return nil, err
		}
		bookings = append(bookings, b)
	}
	return bookings, rows.Err()
}

// BookedSeats returns the seat ids of a show that have a booking_seats row
// (PENDING or CONFIRMED bookings).
func (p *Postgres) BookedSeats(ctx context.Context, showID string) ([]string, error) {
	rows, err := p.pool.Query(ctx, `SELECT seat_id FROM booking_seats WHERE show_id = $1`, showID)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowTo[string])
}

// PublishUnpublished takes up to limit unsent outbox messages, oldest first,
// and calls send for each in turn. A message is marked published only when
// send returned nil. It stops at the first send error, keeps the marks made so
// far, and returns that error.
//
// Everything runs in one transaction, and FOR UPDATE SKIP LOCKED locks the
// rows it took: the relay in the other booking-svc pod skips them instead of
// sending them a second time (ADR-073). If the pod dies mid-batch, the
// transaction rolls back and the rows are sent again later (at-least-once).
func (p *Postgres) PublishUnpublished(ctx context.Context, limit int, send func(OutboxMessage) error) error {
	tx, err := p.pool.Begin(ctx)
	if err != nil {
		return err
	}
	defer tx.Rollback(ctx) // no-op after Commit

	rows, err := tx.Query(ctx,
		`SELECT id::text, routing_key, payload::text FROM outbox
		 WHERE published_at IS NULL ORDER BY created_at LIMIT $1
		 FOR UPDATE SKIP LOCKED`, limit)
	if err != nil {
		return err
	}
	var msgs []OutboxMessage
	for rows.Next() {
		var m OutboxMessage
		var payload string
		if err := rows.Scan(&m.ID, &m.RoutingKey, &payload); err != nil {
			rows.Close()
			return err
		}
		m.Payload = []byte(payload)
		msgs = append(msgs, m)
	}
	rows.Close() // all rows read: the connection is free for the updates below
	if err := rows.Err(); err != nil {
		return err
	}

	var sendErr error
	for _, m := range msgs {
		if sendErr = send(m); sendErr != nil {
			break // the rest stay unpublished, in order, for the next round
		}
		if _, err := tx.Exec(ctx, `UPDATE outbox SET published_at = now() WHERE id = $1`, m.ID); err != nil {
			return err // rolled back: the messages sent in this batch go again (at-least-once)
		}
	}
	if err := tx.Commit(ctx); err != nil {
		return err
	}
	return sendErr
}

// CountUnpublished returns how many outbox messages are still waiting.
func (p *Postgres) CountUnpublished(ctx context.Context) (int, error) {
	var n int
	err := p.pool.QueryRow(ctx, `SELECT count(*) FROM outbox WHERE published_at IS NULL`).Scan(&n)
	return n, err
}

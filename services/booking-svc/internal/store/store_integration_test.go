package store

import (
	"context"
	"errors"
	"fmt"
	"os"
	"testing"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
)

// newTestStore connects to TEST_DATABASE_URL (creating the schema) or skips the test.
func newTestStore(t *testing.T) (*Postgres, *pgxpool.Pool) {
	t.Helper()
	url := os.Getenv("TEST_DATABASE_URL")
	if url == "" {
		t.Skip("TEST_DATABASE_URL not set: skipping the PostgreSQL integration test")
	}
	pool, err := pgxpool.New(context.Background(), url)
	if err != nil {
		t.Fatalf("TEST_DATABASE_URL: %v", err)
	}
	t.Cleanup(pool.Close)
	p := New(pool)
	if err := p.EnsureSchema(context.Background()); err != nil {
		t.Fatalf("schema: %v", err)
	}
	return p, pool
}

func testBooking(show string, seats ...string) Booking {
	return Booking{
		UserID: "11111111-1111-1111-1111-111111111111", ShowID: show, MovieID: "mv-001",
		MovieTitle: "Integration Movie", ShowStartsAt: time.Now().Add(24 * time.Hour),
		Seats: seats, AmountCents: 40000 * int64(len(seats)), Currency: "BDT",
	}
}

func TestIntegrationUniqueStopsSecondBooking(t *testing.T) {
	p, pool := newTestStore(t)
	ctx := context.Background()
	show := fmt.Sprintf("it-show-%d", time.Now().UnixNano())
	t.Cleanup(func() { _, _ = pool.Exec(context.Background(), `DELETE FROM bookings WHERE show_id = $1`, show) })

	first, err := p.CreatePending(ctx, testBooking(show, "C5", "C6"))
	if err != nil {
		t.Fatalf("first booking: %v", err)
	}
	_, err = p.CreatePending(ctx, testBooking(show, "C6", "C7"))
	if !errors.Is(err, ErrSeatTaken) {
		t.Fatalf("second booking of C6: err = %v, want ErrSeatTaken", err)
	}
	t.Logf("second booking of the same seat rejected: %v", err)

	// The failed transaction left nothing behind: C7 is not booked, and there is one booking.
	booked, err := p.BookedSeats(ctx, show)
	if err != nil {
		t.Fatal(err)
	}
	if len(booked) != 2 {
		t.Errorf("booked seats = %v, want only C5 and C6", booked)
	}
	var count int
	if err := pool.QueryRow(ctx, `SELECT count(*) FROM bookings WHERE show_id = $1`, show).Scan(&count); err != nil {
		t.Fatal(err)
	}
	if count != 1 {
		t.Errorf("bookings for the show = %d, want 1", count)
	}

	// Failing the first booking frees its seats for someone else.
	if err := p.Fail(ctx, first.ID, ""); err != nil {
		t.Fatal(err)
	}
	if _, err := p.CreatePending(ctx, testBooking(show, "C6")); err != nil {
		t.Errorf("booking C6 after the first booking failed: %v", err)
	}
}

func TestIntegrationConfirmWritesOutbox(t *testing.T) {
	p, pool := newTestStore(t)
	ctx := context.Background()
	show := fmt.Sprintf("it-show-%d", time.Now().UnixNano())
	eventID := fmt.Sprintf("00000000-0000-4000-8000-%012d", time.Now().UnixNano()%1_000_000_000_000)
	t.Cleanup(func() {
		_, _ = pool.Exec(context.Background(), `DELETE FROM bookings WHERE show_id = $1`, show)
		_, _ = pool.Exec(context.Background(), `DELETE FROM outbox WHERE id = $1`, eventID)
	})

	b, err := p.CreatePending(ctx, testBooking(show, "A10", "A2"))
	if err != nil {
		t.Fatal(err)
	}
	payload := `{"eventId":"` + eventID + `","eventType":"booking.confirmed"}`
	if err := p.Confirm(ctx, b.ID, "pay-1", OutboxMessage{ID: eventID, RoutingKey: "booking.confirmed", Payload: []byte(payload)}); err != nil {
		t.Fatal(err)
	}

	got, err := p.BookingByID(ctx, b.ID)
	if err != nil {
		t.Fatal(err)
	}
	if got.Status != StatusConfirmed || got.PaymentID != "pay-1" || fmt.Sprint(got.Seats) != "[A2 A10]" {
		t.Errorf("booking = %+v, want CONFIRMED, pay-1, seats [A2 A10]", got)
	}

	// The relay gets the exact payload text and marks the row published.
	// (This also marks any other waiting rows of the test database.)
	found := false
	err = p.PublishUnpublished(ctx, 1000, func(m OutboxMessage) error {
		if m.ID == eventID {
			found = true
			if string(m.Payload) != payload {
				t.Errorf("payload = %s, want the exact text %s", m.Payload, payload)
			}
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	if !found {
		t.Fatal("event not in the outbox")
	}
	var unpublished bool
	if err := pool.QueryRow(ctx, `SELECT published_at IS NULL FROM outbox WHERE id = $1`, eventID).Scan(&unpublished); err != nil {
		t.Fatal(err)
	}
	if unpublished {
		t.Error("event still unpublished after a successful send")
	}

	if _, err := p.BookingByID(ctx, "not-a-uuid"); !errors.Is(err, ErrNotFound) {
		t.Errorf("BookingByID(not-a-uuid) = %v, want ErrNotFound", err)
	}
}

// Two relays at once, as with two booking-svc pods: the rows the first relay
// has taken are skipped by the second, so each event is sent once (ADR-073).
func TestIntegrationTwoRelaysSendEachEventOnce(t *testing.T) {
	p, pool := newTestStore(t)
	ctx := context.Background()
	base := time.Now().UnixNano() % 1_000_000_000_000
	var ids []string
	ours := map[string]bool{}
	for i := range 3 {
		id := fmt.Sprintf("00000000-0000-4000-9000-%012d", base+int64(i))
		ids = append(ids, id)
		ours[id] = true
	}
	t.Cleanup(func() { _, _ = pool.Exec(context.Background(), `DELETE FROM outbox WHERE id::text = ANY($1)`, ids) })
	for _, id := range ids {
		if _, err := pool.Exec(ctx, `INSERT INTO outbox (id, routing_key, payload) VALUES ($1, 'booking.confirmed', '{}')`, id); err != nil {
			t.Fatal(err)
		}
	}

	// Relay A takes the batch, then waits inside its first send until relay B has run.
	taken := make(chan struct{})
	release := make(chan struct{})
	doneA := make(chan error, 1)
	var sentByA []string
	go func() {
		first := true
		doneA <- p.PublishUnpublished(ctx, 1000, func(m OutboxMessage) error {
			if first {
				first = false
				close(taken)
				<-release
			}
			if ours[m.ID] {
				sentByA = append(sentByA, m.ID)
			}
			return nil
		})
	}()
	select {
	case <-taken:
	case err := <-doneA:
		t.Fatalf("relay A found nothing to send (err %v)", err)
	}

	var sentByB []string
	err := p.PublishUnpublished(ctx, 1000, func(m OutboxMessage) error {
		if ours[m.ID] {
			sentByB = append(sentByB, m.ID)
		}
		return nil
	})
	close(release)
	if err != nil {
		t.Fatalf("relay B: %v", err)
	}
	if err := <-doneA; err != nil {
		t.Fatalf("relay A: %v", err)
	}

	if len(sentByB) != 0 {
		t.Errorf("relay B sent %v, want none: relay A had them locked", sentByB)
	}
	if len(sentByA) != 3 {
		t.Errorf("relay A sent %v, want all 3", sentByA)
	}
	var left int
	if err := pool.QueryRow(ctx, `SELECT count(*) FROM outbox WHERE id::text = ANY($1) AND published_at IS NULL`, ids).Scan(&left); err != nil {
		t.Fatal(err)
	}
	if left != 0 {
		t.Errorf("%d of the 3 rows still unpublished, want 0", left)
	}
	t.Logf("relay A sent %d, relay B skipped the locked rows", len(sentByA))
}

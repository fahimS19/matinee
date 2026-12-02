package server

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"strings"
	"time"

	"github.com/fahimS19/matinee/services/booking-svc/internal/auth"
	"github.com/fahimS19/matinee/services/booking-svc/internal/holds"
	"github.com/fahimS19/matinee/services/booking-svc/internal/payment"
	"github.com/fahimS19/matinee/services/booking-svc/internal/store"
)

const routingKeyBookingConfirmed = "booking.confirmed"

// dhaka is Asia/Dhaka (UTC+06:00, no daylight saving). A fixed zone avoids
// needing the time zone database in the distroless image.
var dhaka = time.FixedZone("+06:00", 6*60*60)

type bookingRequest struct {
	HoldID     string `json:"holdId"`
	CardNumber string `json:"cardNumber"`
}

// bookingView is a booking as returned by the API.
type bookingView struct {
	ID           string   `json:"id"`
	UserID       string   `json:"userId"`
	ShowID       string   `json:"showId"`
	MovieID      string   `json:"movieId"`
	MovieTitle   string   `json:"movieTitle"`
	ShowStartsAt string   `json:"showStartsAt"`
	Seats        []string `json:"seats"`
	SeatCount    int      `json:"seatCount"`
	AmountCents  int64    `json:"amountCents"`
	Currency     string   `json:"currency"`
	Status       string   `json:"status"`
	PaymentID    *string  `json:"paymentId"` // null until a payment answered
	CreatedAt    string   `json:"createdAt"`
	UpdatedAt    string   `json:"updatedAt"`
}

func toView(b store.Booking) bookingView {
	v := bookingView{
		ID: b.ID, UserID: b.UserID, ShowID: b.ShowID, MovieID: b.MovieID, MovieTitle: b.MovieTitle,
		ShowStartsAt: b.ShowStartsAt.UTC().Format(time.RFC3339),
		Seats:        b.Seats, SeatCount: b.SeatCount, AmountCents: b.AmountCents,
		Currency: b.Currency, Status: b.Status,
		CreatedAt: b.CreatedAt.UTC().Format(time.RFC3339),
		UpdatedAt: b.UpdatedAt.UTC().Format(time.RFC3339),
	}
	if v.Seats == nil {
		v.Seats = []string{}
	}
	if b.PaymentID != "" {
		v.PaymentID = &b.PaymentID
	}
	return v
}

// bookingConfirmedEvent is the booking.confirmed message (ARCHITECTURE.md §2.5).
type bookingConfirmedEvent struct {
	EventID      string   `json:"eventId"`
	EventType    string   `json:"eventType"`
	OccurredAt   string   `json:"occurredAt"`
	BookingID    string   `json:"bookingId"`
	UserID       string   `json:"userId"`
	Email        string   `json:"email"`
	MovieTitle   string   `json:"movieTitle"`
	ShowStartsAt string   `json:"showStartsAt"`
	Seats        []string `json:"seats"`
	AmountCents  int64    `json:"amountCents"`
	Currency     string   `json:"currency"`
}

// createBooking handles POST /api/booking/bookings (flow in ARCHITECTURE.md §2.6).
func (a *api) createBooking(w http.ResponseWriter, r *http.Request) {
	user, ok := a.caller(w, r)
	if !ok {
		return
	}
	var req bookingRequest
	if !decodeBody(w, r, &req) {
		return
	}
	holdID := strings.TrimSpace(req.HoldID)
	if holdID == "" {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "holdId is required")
		return
	}
	if !isCardNumber(req.CardNumber) {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "cardNumber must be 13 to 19 digits")
		return
	}

	// 1. The hold must exist, belong to the caller and still own every seat.
	hold, ok := a.ownHold(w, r, holdID, user.Subject)
	if !ok {
		return
	}

	// 2. Show details from catalog-svc; the price is never taken from the client.
	show, err := a.Catalog.GetShow(r.Context(), hold.ShowID, RequestID(r.Context()))
	if err != nil {
		a.writeCatalogError(w, r, err)
		return
	}

	// 3. PENDING booking + seat rows in one transaction; UNIQUE(show_id, seat_id)
	// is the final guard against double booking.
	booking, err := a.Bookings.CreatePending(r.Context(), store.Booking{
		UserID: user.Subject, ShowID: show.ID, MovieID: show.MovieID, MovieTitle: show.MovieTitle,
		ShowStartsAt: show.StartsAt, Seats: hold.Seats,
		AmountCents: show.PriceCents * int64(len(hold.Seats)), Currency: show.Currency,
	})
	if errors.Is(err, store.ErrSeatTaken) {
		a.releaseHold(r, hold)
		a.metrics.bookings.WithLabelValues("seat_taken").Inc()
		writeError(w, http.StatusConflict, "SEAT_TAKEN", "one or more seats are already booked")
		return
	}
	if err != nil {
		a.internalError(w, r, "create booking", err)
		return
	}

	// From here on a booking row exists. If the client disconnects, the
	// request context is cancelled; WithoutCancel lets us still finish the
	// payment and set CONFIRMED or FAILED, so no booking is left PENDING.
	ctx := context.WithoutCancel(r.Context())

	// 4. Pay. The booking id is the idempotency key, so the client's one retry
	// on a timeout can never charge twice.
	result, err := a.Payments.Pay(ctx, payment.Request{
		IdempotencyKey: booking.ID, BookingID: booking.ID, UserID: user.Subject,
		AmountCents: booking.AmountCents, Currency: booking.Currency, CardNumber: req.CardNumber,
	}, RequestID(r.Context()))
	switch {
	case errors.Is(err, payment.ErrUnavailable):
		// 7. Known limitation: payment-svc may have recorded an APPROVED payment
		// whose answer never arrived. It is stored under this booking id.
		a.logger.Warn("payment unavailable after retry; booking failed (payment may have succeeded)",
			"request_id", RequestID(r.Context()), "booking_id", booking.ID, "error", err)
		if !a.failBooking(ctx, w, r, booking.ID, "", hold) {
			return
		}
		a.metrics.bookings.WithLabelValues("payment_unavailable").Inc()
		writeError(w, http.StatusServiceUnavailable, "DEPENDENCY_UNAVAILABLE", "payment is unavailable, try again")
		return
	case err != nil:
		if a.failBooking(ctx, w, r, booking.ID, "", hold) {
			a.internalError(w, r, "payment", err)
		}
		return
	case result.Status == payment.StatusDeclined:
		// 6. Declined: FAILED, seat rows deleted, hold released.
		if !a.failBooking(ctx, w, r, booking.ID, result.PaymentID, hold) {
			return
		}
		a.metrics.bookings.WithLabelValues("declined").Inc()
		writeError(w, http.StatusPaymentRequired, "PAYMENT_DECLINED", "the payment was declined")
		return
	}

	// 5. Approved: CONFIRMED + payment id + outbox event in one transaction.
	msg, err := confirmedEvent(booking, user, hold.Seats, a.Now())
	if err != nil {
		a.internalError(w, r, "build event", err)
		return
	}
	if err := a.Bookings.Confirm(ctx, booking.ID, result.PaymentID, msg); err != nil {
		a.internalError(w, r, "confirm booking", err)
		return
	}
	a.releaseHold(r, hold) // the seats are now in booking_seats; the hold has done its job
	a.metrics.bookings.WithLabelValues("confirmed").Inc()
	a.logger.Info("booking confirmed", "request_id", RequestID(r.Context()),
		"booking_id", booking.ID, "payment_id", result.PaymentID, "event_id", msg.ID)

	confirmed, err := a.Bookings.BookingByID(ctx, booking.ID)
	if err != nil {
		a.internalError(w, r, "read booking", err)
		return
	}
	writeJSON(w, http.StatusCreated, toView(confirmed))
}

// ownHold loads the hold and checks it belongs to userID and still has all
// its seats. It writes 409 HOLD_EXPIRED / 404 NOT_FOUND / 500 and returns false otherwise.
func (a *api) ownHold(w http.ResponseWriter, r *http.Request, holdID, userID string) (holds.Hold, bool) {
	hold, err := a.Holds.Get(r.Context(), holdID)
	if errors.Is(err, holds.ErrNotFound) {
		writeError(w, http.StatusConflict, "HOLD_EXPIRED", "the hold has expired; select the seats again")
		return holds.Hold{}, false
	}
	if err != nil {
		a.internalError(w, r, "read hold", err)
		return holds.Hold{}, false
	}
	if hold.UserID != userID {
		writeError(w, http.StatusNotFound, "NOT_FOUND", "hold not found") // don't reveal someone else's hold
		return holds.Hold{}, false
	}
	// The hold key and the seat keys expire at almost the same moment; make
	// sure no seat key has gone (or been taken by someone else) in between.
	holders, err := a.Holds.Holders(r.Context(), hold.ShowID, hold.Seats)
	if err != nil {
		a.internalError(w, r, "read held seats", err)
		return holds.Hold{}, false
	}
	for _, h := range holders {
		if h != hold.ID {
			writeError(w, http.StatusConflict, "HOLD_EXPIRED", "the hold has expired; select the seats again")
			return holds.Hold{}, false
		}
	}
	return hold, true
}

// failBooking sets FAILED (deleting the seat rows) and releases the hold. If
// the database update fails it writes a 500 and returns false.
func (a *api) failBooking(ctx context.Context, w http.ResponseWriter, r *http.Request, bookingID, paymentID string, hold holds.Hold) bool {
	if err := a.Bookings.Fail(ctx, bookingID, paymentID); err != nil {
		a.internalError(w, r, "fail booking", err)
		return false
	}
	a.releaseHold(r, hold)
	return true
}

// releaseHold frees the hold; a failure is only logged, because the hold
// expires by itself within 5 minutes anyway.
func (a *api) releaseHold(r *http.Request, hold holds.Hold) {
	if err := a.Holds.Release(context.WithoutCancel(r.Context()), hold); err != nil {
		a.logger.Warn("release hold failed", "request_id", RequestID(r.Context()), "hold_id", hold.ID, "error", err)
	}
}

// confirmedEvent builds the outbox message for a confirmed booking.
func confirmedEvent(b store.Booking, user *auth.Claims, seats []string, now time.Time) (store.OutboxMessage, error) {
	event := bookingConfirmedEvent{
		EventID:      newUUID(),
		EventType:    routingKeyBookingConfirmed,
		OccurredAt:   now.UTC().Format(time.RFC3339),
		BookingID:    b.ID,
		UserID:       user.Subject,
		Email:        user.Email,
		MovieTitle:   b.MovieTitle,
		ShowStartsAt: b.ShowStartsAt.In(dhaka).Format(time.RFC3339), // e.g. 2026-12-10T18:00:00+06:00
		Seats:        seats,
		AmountCents:  b.AmountCents,
		Currency:     b.Currency,
	}
	payload, err := json.Marshal(event)
	if err != nil {
		return store.OutboxMessage{}, err
	}
	return store.OutboxMessage{ID: event.EventID, RoutingKey: routingKeyBookingConfirmed, Payload: payload}, nil
}

// listBookings handles GET /api/booking/bookings: the caller's bookings, newest first.
func (a *api) listBookings(w http.ResponseWriter, r *http.Request) {
	user, ok := a.caller(w, r)
	if !ok {
		return
	}
	bookings, err := a.Bookings.BookingsByUser(r.Context(), user.Subject)
	if err != nil {
		a.internalError(w, r, "list bookings", err)
		return
	}
	views := make([]bookingView, len(bookings))
	for i, b := range bookings {
		views[i] = toView(b)
	}
	writeJSON(w, http.StatusOK, views)
}

// getBooking handles GET /api/booking/bookings/{bookingId}: own bookings only;
// someone else's booking is a 404, as if it did not exist.
func (a *api) getBooking(w http.ResponseWriter, r *http.Request) {
	user, ok := a.caller(w, r)
	if !ok {
		return
	}
	b, err := a.Bookings.BookingByID(r.Context(), r.PathValue("bookingId"))
	if errors.Is(err, store.ErrNotFound) || (err == nil && b.UserID != user.Subject) {
		writeError(w, http.StatusNotFound, "NOT_FOUND", "booking not found")
		return
	}
	if err != nil {
		a.internalError(w, r, "read booking", err)
		return
	}
	writeJSON(w, http.StatusOK, toView(b))
}

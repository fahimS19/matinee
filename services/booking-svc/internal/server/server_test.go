package server

import (
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/fahimS19/matinee/services/booking-svc/internal/catalog"
	"github.com/fahimS19/matinee/services/booking-svc/internal/holds"
	"github.com/fahimS19/matinee/services/booking-svc/internal/payment"
	"github.com/fahimS19/matinee/services/booking-svc/internal/store"
)

func TestHealthz(t *testing.T) {
	env := newTestEnv(t)
	req := env.do(http.MethodGet, "/healthz", "", nil)
	if req.Code != http.StatusOK {
		t.Fatalf("status = %d, want 200", req.Code)
	}
	if req.Header().Get("X-Request-ID") == "" {
		t.Error("X-Request-ID missing from the response")
	}
}

func TestReadyz(t *testing.T) {
	env := newTestEnv(t)
	if rec := env.do(http.MethodGet, "/readyz", "", nil); rec.Code != http.StatusOK {
		t.Fatalf("status = %d, want 200", rec.Code)
	}
	env.holds.pingErr = errBoom // Redis down
	if rec := env.do(http.MethodGet, "/readyz", "", nil); rec.Code != http.StatusServiceUnavailable {
		t.Fatalf("status with Redis down = %d, want 503", rec.Code)
	}
}

func TestSeatMap(t *testing.T) {
	env := newTestEnv(t)
	env.hold(userA, "A2")
	if _, err := env.store.CreatePending(t.Context(), store.Booking{ShowID: showID, Seats: []string{"A1"}}); err != nil {
		t.Fatal(err)
	}

	rec := env.do(http.MethodGet, "/api/booking/shows/"+showID+"/seats", "", nil) // public: no token
	if rec.Code != http.StatusOK {
		t.Fatalf("status = %d, body %s", rec.Code, rec.Body)
	}
	var body struct {
		ShowID string
		Layout catalog.Layout
		Seats  []seatView
	}
	decode(t, rec, &body)
	if len(body.Seats) != 80 || body.Layout.Rows != 8 {
		t.Fatalf("got %d seats, layout %+v; want 80 seats, 8 rows", len(body.Seats), body.Layout)
	}
	want := map[string]string{"A1": seatBooked, "A2": seatHeld, "A3": seatAvailable, "H10": seatAvailable}
	for _, s := range body.Seats {
		if w, ok := want[s.ID]; ok && s.State != w {
			t.Errorf("seat %s = %s, want %s", s.ID, s.State, w)
		}
	}

	if rec := env.do(http.MethodGet, "/api/booking/shows/nope/seats", "", nil); rec.Code != http.StatusNotFound {
		t.Errorf("unknown show: status = %d, want 404", rec.Code)
	}
	env.catalog.err = catalog.ErrUnavailable
	if rec := env.do(http.MethodGet, "/api/booking/shows/"+showID+"/seats", "", nil); rec.Code != http.StatusServiceUnavailable {
		t.Errorf("catalog down: status = %d, want 503", rec.Code)
	}
}

// PostgreSQL or Redis down: the seat map answers 503 DEPENDENCY_UNAVAILABLE,
// like a catalog outage, not 500 INTERNAL (found in the PostgreSQL failure test).
func TestSeatMapStoreDown(t *testing.T) {
	tests := []struct {
		name string
		stop func(env *testEnv)
	}{
		{"postgres down", func(env *testEnv) { env.store.readErr = errors.New("dial tcp: connection refused") }},
		{"redis down", func(env *testEnv) { env.holds.pingErr = errors.New("dial tcp: connection refused") }},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			env := newTestEnv(t)
			tt.stop(env)
			rec := env.do(http.MethodGet, "/api/booking/shows/"+showID+"/seats", "", nil)
			if rec.Code != http.StatusServiceUnavailable {
				t.Fatalf("status = %d, want 503; body %s", rec.Code, rec.Body)
			}
			var body struct{ Error struct{ Code string } }
			decode(t, rec, &body)
			if body.Error.Code != "DEPENDENCY_UNAVAILABLE" {
				t.Errorf("code = %q, want DEPENDENCY_UNAVAILABLE", body.Error.Code)
			}
		})
	}
}

func TestCreateHoldValidation(t *testing.T) {
	env := newTestEnv(t)
	past := env.catalog.shows[showID]
	past.ID = "sh-past"
	past.StartsAt = time.Date(2026, 12, 1, 12, 0, 0, 0, time.UTC) // before the test clock
	env.catalog.shows[past.ID] = past

	cases := []struct {
		name   string
		user   string
		body   any
		status int
		code   string
	}{
		{"no token", "", map[string]any{"showId": showID, "seats": []string{"A1"}}, 401, "UNAUTHORIZED"},
		{"no seats", userA, map[string]any{"showId": showID, "seats": []string{}}, 400, "VALIDATION_ERROR"},
		{"seven seats", userA, map[string]any{"showId": showID, "seats": []string{"A1", "A2", "A3", "A4", "A5", "A6", "A7"}}, 400, "VALIDATION_ERROR"},
		{"duplicate", userA, map[string]any{"showId": showID, "seats": []string{"A1", "A1"}}, 400, "VALIDATION_ERROR"},
		{"not in hall", userA, map[string]any{"showId": showID, "seats": []string{"Z1"}}, 400, "VALIDATION_ERROR"},
		{"seat past row end", userA, map[string]any{"showId": showID, "seats": []string{"A11"}}, 400, "VALIDATION_ERROR"},
		{"no show id", userA, map[string]any{"seats": []string{"A1"}}, 400, "VALIDATION_ERROR"},
		{"past show", userA, map[string]any{"showId": "sh-past", "seats": []string{"A1"}}, 400, "VALIDATION_ERROR"},
		{"unknown show", userA, map[string]any{"showId": "nope", "seats": []string{"A1"}}, 404, "NOT_FOUND"},
		{"not JSON", userA, "just a string", 400, "VALIDATION_ERROR"},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			rec := env.do(http.MethodPost, "/api/booking/holds", c.user, c.body)
			if rec.Code != c.status || errorCode(t, rec) != c.code {
				t.Errorf("got %d %s, want %d %s (body %s)", rec.Code, errorCode(t, rec), c.status, c.code, rec.Body)
			}
		})
	}
	if len(env.holds.holds) != 0 {
		t.Errorf("invalid requests created holds: %v", env.holds.holds)
	}
}

func TestCreateHoldAllOrNothing(t *testing.T) {
	env := newTestEnv(t)
	env.hold(userB, "C6")

	// A wants C5 and C6; C6 is taken, so A gets nothing, and C5 must be free again.
	rec := env.do(http.MethodPost, "/api/booking/holds", userA, map[string]any{"showId": showID, "seats": []string{"C5", "C6"}})
	if rec.Code != http.StatusConflict || errorCode(t, rec) != "SEAT_TAKEN" {
		t.Fatalf("got %d %s, want 409 SEAT_TAKEN", rec.Code, rec.Body)
	}
	holders, _ := env.holds.Holders(t.Context(), showID, []string{"C5"})
	if holders[0] != "" {
		t.Errorf("C5 still held by %q after the failed hold", holders[0])
	}

	// The response carries a hold id and an expiry 5 minutes after "now".
	rec = env.do(http.MethodPost, "/api/booking/holds", userA, map[string]any{"showId": showID, "seats": []string{"C10", "C5"}})
	var body struct{ HoldID, ExpiresAt string }
	decode(t, rec, &body)
	if rec.Code != http.StatusCreated || body.HoldID == "" || body.ExpiresAt != "2026-12-09T12:05:00Z" {
		t.Fatalf("got %d %+v", rec.Code, body)
	}
	if got := env.holds.holds[body.HoldID].Seats; !slices.Equal(got, []string{"C5", "C10"}) {
		t.Errorf("held seats = %v, want hall order [C5 C10]", got)
	}
}

func TestCreateHoldBookedSeat(t *testing.T) {
	env := newTestEnv(t)
	if _, err := env.store.CreatePending(t.Context(), store.Booking{UserID: userB, ShowID: showID, Seats: []string{"C5"}}); err != nil {
		t.Fatal(err)
	}

	// C5 is booked: the whole hold is refused, the message names C5 only,
	// and no seat key is written for C5 or C6.
	rec := env.do(http.MethodPost, "/api/booking/holds", userA, map[string]any{"showId": showID, "seats": []string{"C6", "C5"}})
	var body struct {
		Error struct{ Code, Message string }
	}
	decode(t, rec, &body)
	if rec.Code != http.StatusConflict || body.Error.Code != "SEAT_TAKEN" {
		t.Fatalf("got %d %s, want 409 SEAT_TAKEN", rec.Code, rec.Body)
	}
	if body.Error.Message != "seats already booked: C5" {
		t.Errorf("message = %q, want it to name C5 only", body.Error.Message)
	}
	holders, _ := env.holds.Holders(t.Context(), showID, []string{"C5", "C6"})
	if holders[0] != "" || holders[1] != "" {
		t.Errorf("holders = %q, want no seat keys", holders)
	}

	env.hold(userA, "C6") // the free seat alone can still be held
}

func TestDeleteHold(t *testing.T) {
	env := newTestEnv(t)
	holdID := env.hold(userA, "D1")

	if rec := env.do(http.MethodDelete, "/api/booking/holds/"+holdID, "", nil); rec.Code != http.StatusUnauthorized {
		t.Errorf("no token: status = %d, want 401", rec.Code)
	}
	if rec := env.do(http.MethodDelete, "/api/booking/holds/"+holdID, userB, nil); rec.Code != http.StatusNotFound {
		t.Errorf("someone else's hold: status = %d, want 404", rec.Code)
	}
	if rec := env.do(http.MethodDelete, "/api/booking/holds/"+holdID, userA, nil); rec.Code != http.StatusNoContent {
		t.Errorf("own hold: status = %d, want 204", rec.Code)
	}
	if holders, _ := env.holds.Holders(t.Context(), showID, []string{"D1"}); holders[0] != "" {
		t.Error("D1 still held after DELETE")
	}
	if rec := env.do(http.MethodDelete, "/api/booking/holds/"+holdID, userA, nil); rec.Code != http.StatusNotFound {
		t.Errorf("already released: status = %d, want 404", rec.Code)
	}
}

func book(env *testEnv, userID, holdID, card string) *httptest.ResponseRecorder {
	return env.do(http.MethodPost, "/api/booking/bookings", userID, map[string]string{"holdId": holdID, "cardNumber": card})
}

func TestBookingApproved(t *testing.T) {
	env := newTestEnv(t)
	holdID := env.hold(userA, "C6", "C5")

	rec := book(env, userA, holdID, approvedCard)
	if rec.Code != http.StatusCreated {
		t.Fatalf("status = %d, body %s", rec.Code, rec.Body)
	}
	var b bookingView
	decode(t, rec, &b)
	if b.Status != store.StatusConfirmed || b.PaymentID == nil || *b.PaymentID != "pay-"+b.ID {
		t.Errorf("booking = %+v, want CONFIRMED with paymentId", b)
	}
	if b.AmountCents != 80000 || b.SeatCount != 2 || !slices.Equal(b.Seats, []string{"C5", "C6"}) || b.UserID != userA {
		t.Errorf("booking = %+v", b)
	}

	// Payment was asked with idempotencyKey = bookingId and the server-side price.
	req := env.payments.requests[0]
	if req.IdempotencyKey != b.ID || req.BookingID != b.ID || req.AmountCents != 80000 || req.Currency != "BDT" {
		t.Errorf("payment request = %+v", req)
	}

	// One outbox row holding the event of ARCHITECTURE.md §2.5.
	if len(env.store.outbox) != 1 {
		t.Fatalf("outbox has %d rows, want 1", len(env.store.outbox))
	}
	msg := env.store.outbox[0]
	var event map[string]any
	if err := json.Unmarshal(msg.Payload, &event); err != nil {
		t.Fatal(err)
	}
	if msg.RoutingKey != "booking.confirmed" || event["eventId"] != msg.ID {
		t.Errorf("message = %s %s, event = %v", msg.RoutingKey, msg.ID, event)
	}
	want := map[string]any{
		"eventType": "booking.confirmed", "occurredAt": "2026-12-09T12:00:00Z",
		"bookingId": b.ID, "userId": userA, "email": "1111@example.com",
		"movieTitle": "Test Movie", "showStartsAt": "2026-12-10T18:00:00+06:00",
		"amountCents": float64(80000), "currency": "BDT",
	}
	for k, v := range want {
		if event[k] != v {
			t.Errorf("event[%s] = %v, want %v", k, event[k], v)
		}
	}
	if seats, _ := json.Marshal(event["seats"]); string(seats) != `["C5","C6"]` {
		t.Errorf("event seats = %s", seats)
	}
	if len(event) != 11 {
		t.Errorf("event has %d fields, want exactly the 11 of §2.5: %v", len(event), event)
	}

	// Hold released; the seats now show as BOOKED.
	if _, err := env.holds.Get(t.Context(), holdID); err != holds.ErrNotFound {
		t.Errorf("hold still exists after the booking")
	}
	if booked, _ := env.store.BookedSeats(t.Context(), showID); len(booked) != 2 {
		t.Errorf("booked seats = %v, want C5 and C6", booked)
	}
}

func TestBookingDeclined(t *testing.T) {
	env := newTestEnv(t)
	holdID := env.hold(userA, "E1")

	rec := book(env, userA, holdID, declinedCard)
	if rec.Code != http.StatusPaymentRequired || errorCode(t, rec) != "PAYMENT_DECLINED" {
		t.Fatalf("got %d %s, want 402 PAYMENT_DECLINED", rec.Code, rec.Body)
	}
	assertFailedAndReleased(t, env, holdID)
}

func TestBookingPaymentUnavailable(t *testing.T) {
	env := newTestEnv(t)
	env.payments.err = payment.ErrUnavailable
	holdID := env.hold(userA, "E2")

	rec := book(env, userA, holdID, approvedCard)
	if rec.Code != http.StatusServiceUnavailable || errorCode(t, rec) != "DEPENDENCY_UNAVAILABLE" {
		t.Fatalf("got %d %s, want 503 DEPENDENCY_UNAVAILABLE", rec.Code, rec.Body)
	}
	assertFailedAndReleased(t, env, holdID)
}

// assertFailedAndReleased checks the only booking is FAILED, has no seat
// rows, wrote no event, and its hold is gone.
func assertFailedAndReleased(t *testing.T, env *testEnv, holdID string) {
	t.Helper()
	list, _ := env.store.BookingsByUser(t.Context(), userA)
	if len(list) != 1 || list[0].Status != store.StatusFailed {
		t.Fatalf("bookings = %+v, want one FAILED", list)
	}
	if booked, _ := env.store.BookedSeats(t.Context(), showID); len(booked) != 0 {
		t.Errorf("booked seats = %v, want none", booked)
	}
	if len(env.store.outbox) != 0 {
		t.Errorf("outbox = %v, want empty", env.store.outbox)
	}
	if _, err := env.holds.Get(t.Context(), holdID); err != holds.ErrNotFound {
		t.Error("hold still exists")
	}
	if holders, _ := env.holds.Holders(t.Context(), showID, list[0].Seats); slices.ContainsFunc(holders, func(h string) bool { return h != "" }) {
		t.Error("seat keys still held")
	}
}

func TestBookingHoldChecks(t *testing.T) {
	env := newTestEnv(t)
	holdID := env.hold(userA, "F1")

	if rec := book(env, "", holdID, approvedCard); rec.Code != http.StatusUnauthorized {
		t.Errorf("no token: %d, want 401", rec.Code)
	}
	if rec := book(env, userA, holdID, "4111-1111"); rec.Code != http.StatusBadRequest {
		t.Errorf("bad card: %d, want 400", rec.Code)
	}
	if rec := book(env, userA, "", approvedCard); rec.Code != http.StatusBadRequest {
		t.Errorf("no holdId: %d, want 400", rec.Code)
	}
	if rec := book(env, userB, holdID, approvedCard); rec.Code != http.StatusNotFound {
		t.Errorf("someone else's hold: %d, want 404", rec.Code)
	}
	env.holds.expire(holdID)
	if rec := book(env, userA, holdID, approvedCard); rec.Code != http.StatusConflict || errorCode(t, rec) != "HOLD_EXPIRED" {
		t.Errorf("expired hold: %d %s, want 409 HOLD_EXPIRED", rec.Code, rec.Body)
	}
	if len(env.payments.requests) != 0 || len(env.store.bookings) != 0 {
		t.Error("a rejected request reached payment or the database")
	}
}

func TestBookingSeatAlreadyBooked(t *testing.T) {
	env := newTestEnv(t)
	holdID := env.hold(userA, "G1")
	// Someone booked G1 behind Redis's back (e.g. Redis restarted and lost the hold):
	// the UNIQUE(show_id, seat_id) guard in the database still stops it.
	if _, err := env.store.CreatePending(t.Context(), store.Booking{ShowID: showID, Seats: []string{"G1"}}); err != nil {
		t.Fatal(err)
	}
	rec := book(env, userA, holdID, approvedCard)
	if rec.Code != http.StatusConflict || errorCode(t, rec) != "SEAT_TAKEN" {
		t.Fatalf("got %d %s, want 409 SEAT_TAKEN", rec.Code, rec.Body)
	}
	if len(env.payments.requests) != 0 {
		t.Error("payment called although the seat was taken")
	}
}

func TestGetBookingsOwnOnly(t *testing.T) {
	env := newTestEnv(t)
	first := book(env, userA, env.hold(userA, "H1"), approvedCard)
	second := book(env, userA, env.hold(userA, "H2"), declinedCard)
	if first.Code != http.StatusCreated || second.Code != http.StatusPaymentRequired {
		t.Fatalf("setup: %d, %d", first.Code, second.Code)
	}
	var b bookingView
	decode(t, first, &b)

	if rec := env.do(http.MethodGet, "/api/booking/bookings/"+b.ID, userA, nil); rec.Code != http.StatusOK {
		t.Errorf("own booking: %d, want 200", rec.Code)
	}
	if rec := env.do(http.MethodGet, "/api/booking/bookings/"+b.ID, userB, nil); rec.Code != http.StatusNotFound {
		t.Errorf("someone else's booking: %d, want 404", rec.Code)
	}
	if rec := env.do(http.MethodGet, "/api/booking/bookings/nope", userA, nil); rec.Code != http.StatusNotFound {
		t.Errorf("unknown booking: %d, want 404", rec.Code)
	}
	if rec := env.do(http.MethodGet, "/api/booking/bookings", "", nil); rec.Code != http.StatusUnauthorized {
		t.Errorf("list without token: %d, want 401", rec.Code)
	}

	var listA, listB []bookingView
	decode(t, env.do(http.MethodGet, "/api/booking/bookings", userA, nil), &listA)
	decode(t, env.do(http.MethodGet, "/api/booking/bookings", userB, nil), &listB)
	if len(listA) != 2 || listA[0].Status != store.StatusFailed || listA[1].ID != b.ID {
		t.Errorf("A's list = %+v, want [FAILED, CONFIRMED] newest first", listA)
	}
	if listA[0].Seats == nil || len(listA[0].Seats) != 0 || listA[0].PaymentID == nil {
		t.Errorf("FAILED booking = %+v, want seats [] and the declined paymentId", listA[0])
	}
	if len(listB) != 0 {
		t.Errorf("B's list = %+v, want empty", listB)
	}
}

func TestCardNumberNeverLogged(t *testing.T) {
	env := newTestEnv(t)
	book(env, userA, env.hold(userA, "B1"), approvedCard)
	book(env, userA, env.hold(userA, "B2"), declinedCard)
	env.payments.err = payment.ErrUnavailable
	book(env, userA, env.hold(userA, "B3"), approvedCard)
	env.payments.err = payment.ErrRejected
	book(env, userA, env.hold(userA, "B4"), approvedCard)
	book(env, userA, "no-such-hold", approvedCard)

	logs := env.logs.String()
	if !strings.Contains(logs, `"booking confirmed"`) || !strings.Contains(logs, "payment may have succeeded") {
		t.Fatalf("expected booking log lines are missing; logs:\n%s", logs)
	}
	for _, card := range []string{approvedCard, declinedCard} {
		if strings.Contains(logs, card) {
			t.Errorf("card number %s found in logs", card)
		}
	}
}

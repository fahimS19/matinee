package server

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/rsa"
	"encoding/json"
	"errors"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"sort"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/golang-jwt/jwt/v5"
	"github.com/prometheus/client_golang/prometheus"

	"github.com/fahimS19/matinee/services/booking-svc/internal/auth"
	"github.com/fahimS19/matinee/services/booking-svc/internal/catalog"
	"github.com/fahimS19/matinee/services/booking-svc/internal/holds"
	"github.com/fahimS19/matinee/services/booking-svc/internal/payment"
	"github.com/fahimS19/matinee/services/booking-svc/internal/store"
)

// ---- fake bookings database -------------------------------------------------

type fakeStore struct {
	mu       sync.Mutex
	bookings map[string]store.Booking
	seats    map[string]string // "showId/seatId" → booking id (the UNIQUE constraint)
	outbox   []store.OutboxMessage
	clock    time.Time // advanced on every insert so "newest first" is testable
	readErr  error     // returned by BookedSeats when set (PostgreSQL down)
}

func newFakeStore() *fakeStore {
	return &fakeStore{bookings: map[string]store.Booking{}, seats: map[string]string{}, clock: time.Now()}
}

func (f *fakeStore) Ping(context.Context) error { return nil }

func (f *fakeStore) CreatePending(_ context.Context, b store.Booking) (store.Booking, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, seat := range b.Seats {
		if _, taken := f.seats[b.ShowID+"/"+seat]; taken {
			return store.Booking{}, store.ErrSeatTaken
		}
	}
	f.clock = f.clock.Add(time.Second)
	b.ID = newUUID()
	b.Status = store.StatusPending
	b.SeatCount = len(b.Seats)
	b.CreatedAt, b.UpdatedAt = f.clock, f.clock
	for _, seat := range b.Seats {
		f.seats[b.ShowID+"/"+seat] = b.ID
	}
	f.bookings[b.ID] = b
	return b, nil
}

func (f *fakeStore) Confirm(_ context.Context, id, paymentID string, msg store.OutboxMessage) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	b, ok := f.bookings[id]
	if !ok || b.Status != store.StatusPending {
		return store.ErrNotFound
	}
	b.Status, b.PaymentID = store.StatusConfirmed, paymentID
	f.bookings[id] = b
	f.outbox = append(f.outbox, msg)
	return nil
}

func (f *fakeStore) Fail(_ context.Context, id, paymentID string) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	b := f.bookings[id]
	b.Status, b.PaymentID, b.Seats = store.StatusFailed, paymentID, nil
	f.bookings[id] = b
	for key, owner := range f.seats {
		if owner == id {
			delete(f.seats, key)
		}
	}
	return nil
}

func (f *fakeStore) BookingByID(_ context.Context, id string) (store.Booking, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	b, ok := f.bookings[id]
	if !ok {
		return store.Booking{}, store.ErrNotFound
	}
	return b, nil
}

func (f *fakeStore) BookingsByUser(_ context.Context, userID string) ([]store.Booking, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	out := []store.Booking{}
	for _, b := range f.bookings {
		if b.UserID == userID {
			out = append(out, b)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].CreatedAt.After(out[j].CreatedAt) })
	return out, nil
}

func (f *fakeStore) BookedSeats(_ context.Context, showID string) ([]string, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.readErr != nil {
		return nil, f.readErr
	}
	var out []string
	for key := range f.seats {
		if show, seat, _ := strings.Cut(key, "/"); show == showID {
			out = append(out, seat)
		}
	}
	return out, nil
}

// ---- fake Redis holds -------------------------------------------------------

type fakeHolds struct {
	mu      sync.Mutex
	seats   map[string]string // "showId/seatId" → hold id
	holds   map[string]holds.Hold
	pingErr error
}

func newFakeHolds() *fakeHolds {
	return &fakeHolds{seats: map[string]string{}, holds: map[string]holds.Hold{}}
}

func (f *fakeHolds) Ping(context.Context) error { return f.pingErr }

// Create behaves like the Redis version: SET NX per seat, release on failure.
func (f *fakeHolds) Create(_ context.Context, h holds.Hold) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	var taken []string
	for _, seat := range h.Seats {
		key := h.ShowID + "/" + seat
		if _, exists := f.seats[key]; exists {
			for _, k := range taken {
				delete(f.seats, k)
			}
			return holds.ErrSeatTaken
		}
		f.seats[key] = h.ID
		taken = append(taken, key)
	}
	f.holds[h.ID] = h
	return nil
}

func (f *fakeHolds) Get(_ context.Context, id string) (holds.Hold, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	h, ok := f.holds[id]
	if !ok {
		return holds.Hold{}, holds.ErrNotFound
	}
	return h, nil
}

func (f *fakeHolds) Release(_ context.Context, h holds.Hold) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, seat := range h.Seats {
		key := h.ShowID + "/" + seat
		if f.seats[key] == h.ID { // compare-and-delete
			delete(f.seats, key)
		}
	}
	delete(f.holds, h.ID)
	return nil
}

func (f *fakeHolds) Holders(_ context.Context, showID string, seats []string) ([]string, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.pingErr != nil { // Redis down: every command fails, not only PING
		return nil, f.pingErr
	}
	out := make([]string, len(seats))
	for i, seat := range seats {
		out[i] = f.seats[showID+"/"+seat]
	}
	return out, nil
}

// expire simulates Redis TTL expiry of a whole hold.
func (f *fakeHolds) expire(id string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	h := f.holds[id]
	for _, seat := range h.Seats {
		delete(f.seats, h.ShowID+"/"+seat)
	}
	delete(f.holds, id)
}

// ---- fake catalog and payment clients ---------------------------------------

type fakeCatalog struct {
	shows map[string]catalog.Show
	err   error
}

func (f *fakeCatalog) GetShow(_ context.Context, showID, _ string) (catalog.Show, error) {
	if f.err != nil {
		return catalog.Show{}, f.err
	}
	s, ok := f.shows[showID]
	if !ok {
		return catalog.Show{}, catalog.ErrShowNotFound
	}
	return s, nil
}

type fakePayments struct {
	mu       sync.Mutex
	err      error // returned instead of a result when set
	requests []payment.Request
}

// Pay mimics payment-svc's mock rule: 4000000000000002 is declined.
func (f *fakePayments) Pay(_ context.Context, req payment.Request, _ string) (payment.Result, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.requests = append(f.requests, req)
	if f.err != nil {
		return payment.Result{}, f.err
	}
	status := payment.StatusApproved
	if req.CardNumber == declinedCard {
		status = payment.StatusDeclined
	}
	return payment.Result{PaymentID: "pay-" + req.IdempotencyKey, Status: status}, nil
}

// ---- test environment -------------------------------------------------------

const (
	approvedCard = "4111111111111111"
	declinedCard = "4000000000000002"
	userA        = "11111111-1111-1111-1111-111111111111"
	userB        = "22222222-2222-2222-2222-222222222222"
	showID       = "sh-2026-12-10-h1-1800"
)

type testEnv struct {
	t        *testing.T
	handler  http.Handler
	store    *fakeStore
	holds    *fakeHolds
	catalog  *fakeCatalog
	payments *fakePayments
	logs     *bytes.Buffer
	key      *rsa.PrivateKey
}

// testKey is generated once: RSA key generation is slow.
var testKey = func() *rsa.PrivateKey {
	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		panic(err)
	}
	return key
}()

func newTestEnv(t *testing.T) *testEnv {
	t.Helper()
	startsAt := time.Date(2026, 12, 10, 12, 0, 0, 0, time.UTC) // 18:00 in Dhaka
	env := &testEnv{
		t:        t,
		store:    newFakeStore(),
		holds:    newFakeHolds(),
		payments: &fakePayments{},
		logs:     &bytes.Buffer{},
		key:      testKey,
		catalog: &fakeCatalog{shows: map[string]catalog.Show{
			showID: {
				ID: showID, MovieID: "mv-001", MovieTitle: "Test Movie", StartsAt: startsAt,
				PriceCents: 40000, Currency: "BDT", Layout: catalog.Layout{Rows: 8, SeatsPerRow: 10},
			},
		}},
	}
	env.handler = New(slog.New(slog.NewJSONHandler(env.logs, nil)), prometheus.NewRegistry(), Deps{
		Bookings: env.store,
		Holds:    env.holds,
		Catalog:  env.catalog,
		Payments: env.payments,
		Tokens:   auth.NewVerifier(&testKey.PublicKey),
		Now:      func() time.Time { return startsAt.Add(-24 * time.Hour) },
	})
	return env
}

// token returns a valid bearer token for the user.
func (e *testEnv) token(userID string) string {
	e.t.Helper()
	now := time.Now()
	signed, err := jwt.NewWithClaims(jwt.SigningMethodRS256, auth.Claims{
		Email: userID[:4] + "@example.com",
		RegisteredClaims: jwt.RegisteredClaims{
			Subject: userID, Issuer: auth.Issuer,
			IssuedAt: jwt.NewNumericDate(now), ExpiresAt: jwt.NewNumericDate(now.Add(time.Hour)),
		},
	}).SignedString(e.key)
	if err != nil {
		e.t.Fatal(err)
	}
	return signed
}

// do sends a request as userID ("" = no token) and returns the recorder.
func (e *testEnv) do(method, path, userID string, body any) *httptest.ResponseRecorder {
	e.t.Helper()
	var reader *bytes.Reader
	if body != nil {
		raw, err := json.Marshal(body)
		if err != nil {
			e.t.Fatal(err)
		}
		reader = bytes.NewReader(raw)
	} else {
		reader = bytes.NewReader(nil)
	}
	req := httptest.NewRequest(method, path, reader)
	if userID != "" {
		req.Header.Set("Authorization", "Bearer "+e.token(userID))
	}
	rec := httptest.NewRecorder()
	e.handler.ServeHTTP(rec, req)
	return rec
}

// hold creates a hold and returns its id, failing the test on any other status.
func (e *testEnv) hold(userID string, seats ...string) string {
	e.t.Helper()
	rec := e.do(http.MethodPost, "/api/booking/holds", userID, map[string]any{"showId": showID, "seats": seats})
	if rec.Code != http.StatusCreated {
		e.t.Fatalf("hold %v: status %d, body %s", seats, rec.Code, rec.Body)
	}
	var body struct{ HoldID string }
	decode(e.t, rec, &body)
	return body.HoldID
}

func decode(t *testing.T, rec *httptest.ResponseRecorder, dst any) {
	t.Helper()
	if err := json.Unmarshal(rec.Body.Bytes(), dst); err != nil {
		t.Fatalf("body %q is not JSON: %v", rec.Body, err)
	}
}

// errorCode returns error.code of an error response.
func errorCode(t *testing.T, rec *httptest.ResponseRecorder) string {
	t.Helper()
	var body struct{ Error struct{ Code string } }
	decode(t, rec, &body)
	return body.Error.Code
}

var errBoom = errors.New("boom")

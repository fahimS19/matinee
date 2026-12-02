// Package server builds the service's HTTP handler: the routes plus the
// middleware every request passes through (request ID, log line, metrics).
package server

import (
	"context"
	"encoding/json"
	"log/slog"
	"net/http"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/collectors"
	"github.com/prometheus/client_golang/prometheus/promhttp"

	"github.com/fahimS19/matinee/services/booking-svc/internal/auth"
	"github.com/fahimS19/matinee/services/booking-svc/internal/catalog"
	"github.com/fahimS19/matinee/services/booking-svc/internal/holds"
	"github.com/fahimS19/matinee/services/booking-svc/internal/payment"
	"github.com/fahimS19/matinee/services/booking-svc/internal/store"
)

// readyTimeout bounds each dependency check in /readyz.
const readyTimeout = 2 * time.Second

// The interfaces below are what the handlers need. The real implementations
// live in internal/store, holds, catalog, payment and auth; tests use fakes.

// BookingStore is the bookings database.
type BookingStore interface {
	Ping(ctx context.Context) error
	CreatePending(ctx context.Context, b store.Booking) (store.Booking, error)
	Confirm(ctx context.Context, bookingID, paymentID string, msg store.OutboxMessage) error
	Fail(ctx context.Context, bookingID, paymentID string) error
	BookingByID(ctx context.Context, id string) (store.Booking, error)
	BookingsByUser(ctx context.Context, userID string) ([]store.Booking, error)
	BookedSeats(ctx context.Context, showID string) ([]string, error)
}

// SeatHolds is the Redis seat-hold store.
type SeatHolds interface {
	Ping(ctx context.Context) error
	Create(ctx context.Context, h holds.Hold) error
	Get(ctx context.Context, holdID string) (holds.Hold, error)
	Release(ctx context.Context, h holds.Hold) error
	Holders(ctx context.Context, showID string, seats []string) ([]string, error)
}

// CatalogClient reads shows from catalog-svc.
type CatalogClient interface {
	GetShow(ctx context.Context, showID, requestID string) (catalog.Show, error)
}

// PaymentClient charges a card through payment-svc.
type PaymentClient interface {
	Pay(ctx context.Context, req payment.Request, requestID string) (payment.Result, error)
}

// TokenVerifier checks a bearer token.
type TokenVerifier interface {
	Verify(token string) (*auth.Claims, error)
}

// Deps are the handler's dependencies. Now is optional (default time.Now).
type Deps struct {
	Bookings BookingStore
	Holds    SeatHolds
	Catalog  CatalogClient
	Payments PaymentClient
	Tokens   TokenVerifier
	Now      func() time.Time
}

type api struct {
	Deps
	logger  *slog.Logger
	metrics businessMetrics
}

// businessMetrics count what happens to holds and bookings.
type businessMetrics struct {
	holds    *prometheus.CounterVec // result: created | seat_taken
	bookings *prometheus.CounterVec // status: confirmed | declined | payment_unavailable | seat_taken
}

func newBusinessMetrics(registry prometheus.Registerer) businessMetrics {
	m := businessMetrics{
		holds: prometheus.NewCounterVec(prometheus.CounterOpts{
			Name: "booking_holds_total",
			Help: "Seat hold attempts, by result.",
		}, []string{"result"}),
		bookings: prometheus.NewCounterVec(prometheus.CounterOpts{
			Name: "bookings_total",
			Help: "Booking attempts that reached the database, by outcome.",
		}, []string{"status"}),
	}
	registry.MustRegister(m.holds, m.bookings)
	// Create every series at 0, so dashboards and rate() see them from the start.
	for _, r := range []string{"created", "seat_taken"} {
		m.holds.WithLabelValues(r)
	}
	for _, s := range []string{"confirmed", "declined", "payment_unavailable", "seat_taken"} {
		m.bookings.WithLabelValues(s)
	}
	return m
}

// New returns the HTTP handler. Metrics are registered on registry; main
// passes the same registry to the outbox relay for booking_outbox_pending.
func New(logger *slog.Logger, registry *prometheus.Registry, deps Deps) http.Handler {
	registry.MustRegister(
		collectors.NewGoCollector(),                                       // go_* (goroutines, GC, heap)
		collectors.NewProcessCollector(collectors.ProcessCollectorOpts{}), // process_* (CPU, memory)
	)
	httpMetrics := newHTTPMetrics(registry)

	if deps.Now == nil {
		deps.Now = time.Now
	}
	a := &api{Deps: deps, logger: logger, metrics: newBusinessMetrics(registry)}

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", healthz)
	mux.HandleFunc("GET /readyz", a.readyz)
	mux.Handle("GET /metrics", promhttp.HandlerFor(registry, promhttp.HandlerOpts{}))
	mux.HandleFunc("GET /api/booking/shows/{showId}/seats", a.seatMap)
	mux.HandleFunc("POST /api/booking/holds", a.createHold)
	mux.HandleFunc("DELETE /api/booking/holds/{holdId}", a.deleteHold)
	mux.HandleFunc("POST /api/booking/bookings", a.createBooking)
	mux.HandleFunc("GET /api/booking/bookings", a.listBookings)
	mux.HandleFunc("GET /api/booking/bookings/{bookingId}", a.getBooking)

	return observe(mux, logger, httpMetrics)
}

// healthz answers "is the process alive?" (Kubernetes liveness probe).
func healthz(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

// readyz answers "can this instance serve traffic?" (readiness probe):
// PostgreSQL and Redis must answer. RabbitMQ is deliberately not checked:
// bookings keep working while it is down and the outbox sends events later.
func (a *api) readyz(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), readyTimeout)
	defer cancel()
	if err := a.Bookings.Ping(ctx); err != nil {
		a.logger.Warn("not ready: database unreachable", "request_id", RequestID(r.Context()), "error", err)
		writeJSON(w, http.StatusServiceUnavailable, map[string]string{"status": "unavailable"})
		return
	}
	if err := a.Holds.Ping(ctx); err != nil {
		a.logger.Warn("not ready: redis unreachable", "request_id", RequestID(r.Context()), "error", err)
		writeJSON(w, http.StatusServiceUnavailable, map[string]string{"status": "unavailable"})
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

func writeJSON(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body) // the client may have gone away; nothing useful to do then
}

// writeError writes the error format of ARCHITECTURE.md §2.2.
func writeError(w http.ResponseWriter, status int, code, message string) {
	writeJSON(w, status, map[string]any{
		"error": map[string]string{"code": code, "message": message},
	})
}

// internalError logs the cause (never request bodies, card numbers or tokens)
// and returns a generic 500.
func (a *api) internalError(w http.ResponseWriter, r *http.Request, action string, err error) {
	a.logger.Error(action+" failed", "request_id", RequestID(r.Context()), "error", err)
	writeError(w, http.StatusInternalServerError, "INTERNAL", "something went wrong")
}

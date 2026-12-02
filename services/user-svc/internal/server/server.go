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

	"github.com/fahimS19/matinee/services/user-svc/internal/auth"
	"github.com/fahimS19/matinee/services/user-svc/internal/store"
)

// readyTimeout bounds the database ping in /readyz.
const readyTimeout = 2 * time.Second

// UserStore is the database access the handlers need. store.Postgres
// implements it; tests use an in-memory fake.
type UserStore interface {
	CreateUser(ctx context.Context, email, name, passwordHash string) (store.User, error)
	UserByEmail(ctx context.Context, email string) (store.User, error)
	UserByID(ctx context.Context, id string) (store.User, error)
	Ping(ctx context.Context) error
}

// Deps are the handler's dependencies.
type Deps struct {
	Users  UserStore
	Tokens *auth.Tokens
}

type api struct {
	logger *slog.Logger
	users  UserStore
	tokens *auth.Tokens
}

// New returns the HTTP handler. Each call creates its own metrics registry,
// so tests can build several handlers without "duplicate metrics" errors.
func New(logger *slog.Logger, deps Deps) http.Handler {
	registry := prometheus.NewRegistry()
	registry.MustRegister(
		collectors.NewGoCollector(),                                       // go_* (goroutines, GC, heap)
		collectors.NewProcessCollector(collectors.ProcessCollectorOpts{}), // process_* (CPU, memory)
	)
	metrics := newHTTPMetrics(registry)

	a := &api{logger: logger, users: deps.Users, tokens: deps.Tokens}

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", healthz)
	mux.HandleFunc("GET /readyz", a.readyz)
	mux.Handle("GET /metrics", promhttp.HandlerFor(registry, promhttp.HandlerOpts{}))
	mux.HandleFunc("POST /api/users/register", a.register)
	mux.HandleFunc("POST /api/users/login", a.login)
	mux.HandleFunc("GET /api/users/me", a.me)

	return observe(mux, logger, metrics)
}

// healthz answers "is the process alive?" (Kubernetes liveness probe).
func healthz(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

// readyz answers "can this instance serve traffic?" (readiness probe):
// only when PostgreSQL answers.
func (a *api) readyz(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), readyTimeout)
	defer cancel()
	if err := a.users.Ping(ctx); err != nil {
		a.logger.Warn("not ready: database unreachable", "request_id", RequestID(r.Context()), "error", err)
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

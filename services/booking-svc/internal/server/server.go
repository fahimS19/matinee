// Package server builds the service's HTTP handler: the routes plus the
// middleware every request passes through (request ID, log line, metrics).
package server

import (
	"encoding/json"
	"log/slog"
	"net/http"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/collectors"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

// New returns the HTTP handler. Each call creates its own metrics registry,
// so tests can build several handlers without "duplicate metrics" errors.
func New(logger *slog.Logger) http.Handler {
	registry := prometheus.NewRegistry()
	registry.MustRegister(
		collectors.NewGoCollector(),                                       // go_* (goroutines, GC, heap)
		collectors.NewProcessCollector(collectors.ProcessCollectorOpts{}), // process_* (CPU, memory)
	)
	metrics := newHTTPMetrics(registry)

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", healthz)
	mux.HandleFunc("GET /readyz", readyz)
	mux.Handle("GET /metrics", promhttp.HandlerFor(registry, promhttp.HandlerOpts{}))

	return observe(mux, logger, metrics)
}

// healthz answers "is the process alive?" (Kubernetes liveness probe).
func healthz(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

// readyz answers "can this instance serve traffic?" (readiness probe).
// It will check PostgreSQL, Redis and RabbitMQ once the service uses them.
func readyz(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

func writeJSON(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body) // the client may have gone away; nothing useful to do then
}

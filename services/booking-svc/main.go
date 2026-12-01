// Command booking-svc serves seat maps, seat holds and bookings.
// This file only wires configuration, logging, the HTTP server and shutdown;
// routes and middleware live in internal/server.
package main

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"github.com/fahimS19/matinee/services/booking-svc/internal/server"
)

const (
	serviceName     = "booking-svc"
	shutdownTimeout = 20 * time.Second
)

func main() {
	port := getEnv("PORT", "8080")
	logger := newLogger(getEnv("LOG_LEVEL", "info"))

	srv := &http.Server{
		Addr:              ":" + port,
		Handler:           server.New(logger),
		ReadHeaderTimeout: 5 * time.Second, // protects against clients that never finish sending headers
	}

	// ctx is cancelled when SIGTERM (sent by Kubernetes) or SIGINT (Ctrl+C) arrives.
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
	defer stop()

	go func() {
		logger.Info("server starting", "port", port)
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			logger.Error("server failed", "error", err)
			os.Exit(1)
		}
	}()

	<-ctx.Done()
	logger.Info("shutting down")

	// Shutdown stops accepting new connections and waits for in-flight requests,
	// but never longer than shutdownTimeout.
	shutdownCtx, cancel := context.WithTimeout(context.Background(), shutdownTimeout)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil {
		logger.Error("shutdown did not finish in time", "error", err)
		return
	}
	logger.Info("stopped")
}

// getEnv returns the environment variable, or fallback when it is unset or empty.
func getEnv(key, fallback string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}
	return fallback
}

// newLogger writes one JSON object per line to stdout with the fields
// ts, level, service and msg (ARCHITECTURE.md §2.2).
func newLogger(level string) *slog.Logger {
	var lvl slog.Level
	if err := lvl.UnmarshalText([]byte(level)); err != nil {
		lvl = slog.LevelInfo // unknown LOG_LEVEL: fall back to info instead of crashing
	}
	handler := slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
		Level: lvl,
		ReplaceAttr: func(_ []string, a slog.Attr) slog.Attr {
			switch a.Key {
			case slog.TimeKey:
				a.Key = "ts"
				a.Value = slog.TimeValue(a.Value.Time().UTC()) // same time zone in every service's logs
			case slog.LevelKey:
				a.Value = slog.StringValue(strings.ToLower(a.Value.String()))
			}
			return a
		},
	})
	return slog.New(handler).With("service", serviceName)
}

// Command booking-svc serves seat maps, seat holds and bookings.
// This file only wires configuration, logging, the data stores, the clients,
// the outbox relay, the HTTP server and shutdown; the logic lives in internal/.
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

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/prometheus/client_golang/prometheus"
	"github.com/redis/go-redis/v9"

	"github.com/fahimS19/matinee/services/booking-svc/internal/auth"
	"github.com/fahimS19/matinee/services/booking-svc/internal/catalog"
	"github.com/fahimS19/matinee/services/booking-svc/internal/events"
	"github.com/fahimS19/matinee/services/booking-svc/internal/holds"
	"github.com/fahimS19/matinee/services/booking-svc/internal/outbox"
	"github.com/fahimS19/matinee/services/booking-svc/internal/payment"
	"github.com/fahimS19/matinee/services/booking-svc/internal/server"
	"github.com/fahimS19/matinee/services/booking-svc/internal/store"
)

const (
	serviceName     = "booking-svc"
	shutdownTimeout = 20 * time.Second

	// The schema step is retried so a pod that starts before PostgreSQL
	// waits a little instead of crash-looping straight away (ADR-035).
	schemaRetryEvery = 2 * time.Second
	schemaRetryFor   = 30 * time.Second
)

func main() {
	port := getEnv("PORT", "8080")
	if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
		os.Exit(runHealthcheck(port)) // Docker HEALTHCHECK, see healthcheck.go
	}
	logger := newLogger(getEnv("LOG_LEVEL", "info"))

	// Fail fast on missing configuration, before accepting any traffic.
	// Values are never logged: the URLs can contain passwords.
	required := map[string]string{}
	for _, key := range []string{"DATABASE_URL", "REDIS_URL", "RABBITMQ_URL", "CATALOG_URL", "PAYMENT_URL", "JWT_PUBLIC_KEY_FILE"} {
		required[key] = os.Getenv(key)
		if required[key] == "" {
			logger.Error(key + " is not set")
			os.Exit(1)
		}
	}
	tokens, err := auth.LoadVerifier(required["JWT_PUBLIC_KEY_FILE"])
	if err != nil {
		logger.Error("cannot load the JWT public key (JWT_PUBLIC_KEY_FILE)", "error", err)
		os.Exit(1)
	}
	redisOptions, err := redis.ParseURL(required["REDIS_URL"])
	if err != nil {
		logger.Error("invalid REDIS_URL")
		os.Exit(1)
	}

	// ctx is cancelled when SIGTERM (sent by Kubernetes) or SIGINT (Ctrl+C) arrives.
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
	defer stop()

	// pgxpool.New only checks the URL; connections are opened when first used.
	pool, err := pgxpool.New(ctx, required["DATABASE_URL"])
	if err != nil {
		logger.Error("invalid DATABASE_URL", "error", err)
		os.Exit(1)
	}
	defer pool.Close()
	bookings := store.New(pool)

	if err := ensureSchema(ctx, bookings, logger); err != nil {
		logger.Error("cannot create database schema", "error", err)
		pool.Close() // os.Exit skips deferred calls
		os.Exit(1)
	}

	// The Redis client connects lazily and reconnects by itself.
	redisClient := redis.NewClient(redisOptions)
	defer redisClient.Close()

	registry := prometheus.NewRegistry()

	// The outbox relay runs in the background until ctx is cancelled.
	publisher := events.NewPublisher(required["RABBITMQ_URL"])
	defer publisher.Close()
	relay := outbox.NewRelay(bookings, publisher, logger, registry)
	relayDone := make(chan struct{})
	go func() {
		defer close(relayDone)
		relay.Run(ctx)
	}()

	srv := &http.Server{
		Addr: ":" + port,
		Handler: server.New(logger, registry, server.Deps{
			Bookings: bookings,
			Holds:    holds.New(redisClient),
			Catalog:  catalog.New(required["CATALOG_URL"]),
			Payments: payment.New(required["PAYMENT_URL"]),
			Tokens:   tokens,
		}),
		ReadHeaderTimeout: 5 * time.Second, // protects against clients that never finish sending headers
	}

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
	// but never longer than shutdownTimeout. Then the relay is waited for, and
	// RabbitMQ, Redis and the pool are closed (defers run in reverse order).
	shutdownCtx, cancel := context.WithTimeout(context.Background(), shutdownTimeout)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil {
		logger.Error("shutdown did not finish in time", "error", err)
		return
	}
	<-relayDone
	logger.Info("stopped")
}

// ensureSchema runs the embedded schema, retrying while the database is not
// reachable yet, for at most schemaRetryFor.
func ensureSchema(ctx context.Context, bookings *store.Postgres, logger *slog.Logger) error {
	deadline := time.Now().Add(schemaRetryFor)
	for {
		err := bookings.EnsureSchema(ctx)
		if err == nil {
			logger.Info("database schema ready")
			return nil
		}
		if time.Now().After(deadline) || ctx.Err() != nil {
			return err
		}
		logger.Warn("database not ready, retrying", "error", err, "retry_in", schemaRetryEvery.String())
		select {
		case <-time.After(schemaRetryEvery):
		case <-ctx.Done():
			return ctx.Err()
		}
	}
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

// Package outbox publishes the events stored in the outbox table to RabbitMQ
// (transactional outbox, ADR-038). Delivery is at-least-once: if the process
// stops after RabbitMQ confirmed a message but before it is marked published,
// the message is sent again, and consumers deduplicate by eventId.
package outbox

import (
	"context"
	"log/slog"
	"time"

	"github.com/prometheus/client_golang/prometheus"

	"github.com/fahimS19/matinee/services/booking-svc/internal/store"
)

const (
	batchSize      = 50
	interval       = 1 * time.Second  // how often to look for new rows
	maxBackoff     = 30 * time.Second // longest wait after repeated failures
	publishTimeout = 5 * time.Second  // per message, includes waiting for the confirm
)

// Store is the outbox access the relay needs; store.Postgres implements it.
type Store interface {
	Unpublished(ctx context.Context, limit int) ([]store.OutboxMessage, error)
	MarkPublished(ctx context.Context, id string) error
	CountUnpublished(ctx context.Context) (int, error)
}

// Publisher sends one message and returns after the broker confirmed it.
// Connect (re)connects when needed and is a no-op when already connected.
type Publisher interface {
	Connect() error
	Publish(ctx context.Context, routingKey, messageID string, body []byte) error
}

// Relay moves outbox rows to RabbitMQ.
type Relay struct {
	store     Store
	publisher Publisher
	logger    *slog.Logger
	pending   prometheus.Gauge
}

// NewRelay builds a relay and registers the booking_outbox_pending gauge.
func NewRelay(s Store, p Publisher, logger *slog.Logger, registry prometheus.Registerer) *Relay {
	pending := prometheus.NewGauge(prometheus.GaugeOpts{
		Name: "booking_outbox_pending",
		Help: "Outbox events not yet confirmed by RabbitMQ.",
	})
	registry.MustRegister(pending)
	return &Relay{store: s, publisher: p, logger: logger, pending: pending}
}

// Run publishes pending rows every second until ctx is cancelled. After a
// failure (RabbitMQ or PostgreSQL down) it waits 1 s, 2 s, 4 s … up to 30 s
// before trying again, so a long outage doesn't flood the logs.
func (r *Relay) Run(ctx context.Context) {
	wait := interval
	for {
		select {
		case <-ctx.Done():
			return
		case <-time.After(wait):
		}

		if err := r.PublishPending(ctx); err != nil {
			if ctx.Err() != nil {
				return // shutting down; not an error worth logging
			}
			wait = min(wait*2, maxBackoff)
			r.logger.Warn("outbox publish failed, will retry", "error", err, "retry_in", wait.String())
		} else {
			wait = interval
		}

		if n, err := r.store.CountUnpublished(ctx); err == nil {
			r.pending.Set(float64(n))
		}
	}
}

// PublishPending sends up to one batch of unpublished rows, oldest first, and
// marks each as published only after RabbitMQ confirmed it. It stops at the
// first error so the order is kept and the rest wait for the next round.
func (r *Relay) PublishPending(ctx context.Context) error {
	// Connect even when the outbox is empty: it declares the exchange at
	// startup (so consumers can bind to it) and notices a dropped connection.
	if err := r.publisher.Connect(); err != nil {
		return err
	}
	msgs, err := r.store.Unpublished(ctx, batchSize)
	if err != nil {
		return err
	}
	for _, m := range msgs {
		pubCtx, cancel := context.WithTimeout(ctx, publishTimeout)
		err := r.publisher.Publish(pubCtx, m.RoutingKey, m.ID, m.Payload)
		cancel()
		if err != nil {
			return err
		}
		if err := r.store.MarkPublished(ctx, m.ID); err != nil {
			return err // the message was sent; it will be sent once more (at-least-once)
		}
		r.logger.Info("event published", "event_id", m.ID, "routing_key", m.RoutingKey)
	}
	return nil
}

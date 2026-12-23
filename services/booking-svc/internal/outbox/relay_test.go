package outbox

import (
	"context"
	"errors"
	"io"
	"log/slog"
	"testing"

	"github.com/prometheus/client_golang/prometheus"

	"github.com/fahimS19/matinee/services/booking-svc/internal/store"
)

type fakeStore struct {
	msgs      []store.OutboxMessage
	published map[string]bool
}

func (f *fakeStore) unpublished(limit int) []store.OutboxMessage {
	var out []store.OutboxMessage
	for _, m := range f.msgs {
		if !f.published[m.ID] && len(out) < limit {
			out = append(out, m)
		}
	}
	return out
}

// PublishUnpublished behaves like the PostgreSQL version without the locking:
// mark after each successful send, stop at the first error.
func (f *fakeStore) PublishUnpublished(_ context.Context, limit int, send func(store.OutboxMessage) error) error {
	for _, m := range f.unpublished(limit) {
		if err := send(m); err != nil {
			return err
		}
		f.published[m.ID] = true
	}
	return nil
}

func (f *fakeStore) CountUnpublished(_ context.Context) (int, error) {
	return len(f.unpublished(len(f.msgs))), nil
}

type fakePublisher struct {
	fail   bool
	failOn string // fail only this message id ("" = no such message)
	sent   []string
}

func (f *fakePublisher) Connect() error {
	if f.fail {
		return errors.New("connection refused")
	}
	return nil
}

func (f *fakePublisher) Publish(_ context.Context, _, messageID string, _ []byte) error {
	if f.fail || messageID == f.failOn {
		return errors.New("connection refused")
	}
	f.sent = append(f.sent, messageID)
	return nil
}

func newTestRelay(s *fakeStore, p *fakePublisher) *Relay {
	return NewRelay(s, p, slog.New(slog.NewJSONHandler(io.Discard, nil)), prometheus.NewRegistry())
}

func TestPublishPending(t *testing.T) {
	s := &fakeStore{
		msgs: []store.OutboxMessage{
			{ID: "e1", RoutingKey: "booking.confirmed", Payload: []byte(`{}`)},
			{ID: "e2", RoutingKey: "booking.confirmed", Payload: []byte(`{}`)},
		},
		published: map[string]bool{},
	}
	p := &fakePublisher{fail: true}
	r := newTestRelay(s, p)

	// RabbitMQ down: nothing is marked published.
	if err := r.PublishPending(context.Background()); err == nil {
		t.Fatal("want an error while the publisher fails")
	}
	if len(s.published) != 0 {
		t.Fatalf("published = %v, want none", s.published)
	}

	// RabbitMQ back: both go out, in order, and are marked.
	p.fail = false
	if err := r.PublishPending(context.Background()); err != nil {
		t.Fatalf("PublishPending: %v", err)
	}
	if len(p.sent) != 2 || p.sent[0] != "e1" || p.sent[1] != "e2" {
		t.Errorf("sent = %v, want [e1 e2]", p.sent)
	}
	if !s.published["e1"] || !s.published["e2"] {
		t.Errorf("published = %v, want e1 and e2", s.published)
	}
}

func TestPublishPendingStopsAtFirstFailure(t *testing.T) {
	s := &fakeStore{
		msgs: []store.OutboxMessage{
			{ID: "e1", RoutingKey: "booking.confirmed", Payload: []byte(`{}`)},
			{ID: "e2", RoutingKey: "booking.confirmed", Payload: []byte(`{}`)},
			{ID: "e3", RoutingKey: "booking.confirmed", Payload: []byte(`{}`)},
		},
		published: map[string]bool{},
	}
	p := &fakePublisher{failOn: "e2"}
	r := newTestRelay(s, p)

	// e1 goes out and stays marked; e2 fails; e3 is not tried, so the order is kept.
	if err := r.PublishPending(context.Background()); err == nil {
		t.Fatal("want the error of e2")
	}
	if len(p.sent) != 1 || p.sent[0] != "e1" {
		t.Errorf("sent = %v, want [e1]", p.sent)
	}
	if !s.published["e1"] || s.published["e2"] || s.published["e3"] {
		t.Errorf("published = %v, want only e1", s.published)
	}
	if n, _ := s.CountUnpublished(context.Background()); n != 2 {
		t.Errorf("unpublished = %d, want 2", n)
	}
}

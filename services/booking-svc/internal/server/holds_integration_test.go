package server

import (
	"bytes"
	"context"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"testing"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/prometheus/client_golang/prometheus"
	"github.com/redis/go-redis/v9"

	"github.com/fahimS19/matinee/services/booking-svc/internal/auth"
	"github.com/fahimS19/matinee/services/booking-svc/internal/catalog"
	"github.com/fahimS19/matinee/services/booking-svc/internal/holds"
	"github.com/fahimS19/matinee/services/booking-svc/internal/store"
)

// TestIntegrationHoldBookedSeat books a seat in PostgreSQL, then tries to hold
// it through the HTTP handler with real Redis: 409 and no seat keys written.
func TestIntegrationHoldBookedSeat(t *testing.T) {
	dbURL, redisURL := os.Getenv("TEST_DATABASE_URL"), os.Getenv("TEST_REDIS_URL")
	if dbURL == "" || redisURL == "" {
		t.Skip("TEST_DATABASE_URL and TEST_REDIS_URL not both set: skipping the hold-vs-booking integration test")
	}
	ctx := context.Background()

	pool, err := pgxpool.New(ctx, dbURL)
	if err != nil {
		t.Fatalf("TEST_DATABASE_URL: %v", err)
	}
	t.Cleanup(pool.Close)
	bookings := store.New(pool)
	if err := bookings.EnsureSchema(ctx); err != nil {
		t.Fatalf("schema: %v", err)
	}

	opts, err := redis.ParseURL(redisURL)
	if err != nil {
		t.Fatalf("TEST_REDIS_URL: %v", err)
	}
	client := redis.NewClient(opts)
	t.Cleanup(func() { _ = client.Close() })
	seatHolds := holds.New(client)
	if err := seatHolds.Ping(ctx); err != nil {
		t.Fatalf("redis not reachable: %v", err)
	}

	// A show id no other run uses, so leftovers of a crashed run don't matter.
	show := fmt.Sprintf("it-show-%d", time.Now().UnixNano())
	t.Cleanup(func() { _, _ = pool.Exec(context.Background(), `DELETE FROM bookings WHERE show_id = $1`, show) })
	startsAt := time.Now().Add(24 * time.Hour)

	env := &testEnv{t: t, key: testKey}
	env.handler = New(slog.New(slog.NewJSONHandler(&bytes.Buffer{}, nil)), prometheus.NewRegistry(), Deps{
		Bookings: bookings,
		Holds:    seatHolds,
		Catalog: &fakeCatalog{shows: map[string]catalog.Show{show: {
			ID: show, MovieID: "mv-001", MovieTitle: "Integration Movie", StartsAt: startsAt,
			PriceCents: 40000, Currency: "BDT", Layout: catalog.Layout{Rows: 8, SeatsPerRow: 10},
		}}},
		Payments: &fakePayments{},
		Tokens:   auth.NewVerifier(&testKey.PublicKey),
	})

	_, err = bookings.CreatePending(ctx, store.Booking{
		UserID: userB, ShowID: show, MovieID: "mv-001", MovieTitle: "Integration Movie",
		ShowStartsAt: startsAt, Seats: []string{"C5"}, AmountCents: 40000, Currency: "BDT",
	})
	if err != nil {
		t.Fatalf("booking C5: %v", err)
	}

	rec := env.do(http.MethodPost, "/api/booking/holds", userA, map[string]any{"showId": show, "seats": []string{"C5", "C6"}})
	if rec.Code != http.StatusConflict || errorCode(t, rec) != "SEAT_TAKEN" {
		t.Fatalf("hold of booked C5: got %d %s, want 409 SEAT_TAKEN", rec.Code, rec.Body)
	}
	t.Logf("hold of a booked seat rejected: %s", bytes.TrimSpace(rec.Body.Bytes()))

	holders, err := seatHolds.Holders(ctx, show, []string{"C5", "C6"})
	if err != nil {
		t.Fatal(err)
	}
	if holders[0] != "" || holders[1] != "" {
		t.Errorf("holders = %q, want no seat keys in Redis", holders)
	}
}

package holds

import (
	"context"
	"errors"
	"fmt"
	"os"
	"sync"
	"testing"
	"time"

	"github.com/redis/go-redis/v9"
)

// newTestRedis connects to TEST_REDIS_URL or skips the test.
func newTestRedis(t *testing.T) *Redis {
	t.Helper()
	url := os.Getenv("TEST_REDIS_URL")
	if url == "" {
		t.Skip("TEST_REDIS_URL not set: skipping the Redis integration test")
	}
	opts, err := redis.ParseURL(url)
	if err != nil {
		t.Fatalf("TEST_REDIS_URL: %v", err)
	}
	client := redis.NewClient(opts)
	t.Cleanup(func() { _ = client.Close() })
	r := New(client)
	if err := r.Ping(t.Context()); err != nil {
		t.Fatalf("redis not reachable: %v", err)
	}
	return r
}

// testShow returns a show id no other test run uses, so runs don't collide.
func testShow() string {
	return fmt.Sprintf("it-show-%d", time.Now().UnixNano())
}

func TestIntegrationConcurrentHoldsOneWins(t *testing.T) {
	r := newTestRedis(t)
	show := testShow()

	const attempts = 20
	var wg sync.WaitGroup
	results := make([]error, attempts)
	start := make(chan struct{}) // released at once so the goroutines really race
	for i := range attempts {
		wg.Add(1)
		go func() {
			defer wg.Done()
			<-start
			results[i] = r.Create(context.Background(), Hold{
				ID: fmt.Sprintf("hold-%d", i), UserID: "user", ShowID: show, Seats: []string{"A1"},
			})
		}()
	}
	close(start)
	wg.Wait()

	wins, taken := 0, 0
	var winner Hold
	for i, err := range results {
		switch {
		case err == nil:
			wins++
			winner = Hold{ID: fmt.Sprintf("hold-%d", i), ShowID: show, Seats: []string{"A1"}}
		case errors.Is(err, ErrSeatTaken):
			taken++
		default:
			t.Errorf("attempt %d: unexpected error %v", i, err)
		}
	}
	t.Logf("%d concurrent holds on one seat: %d won, %d got SEAT_TAKEN", attempts, wins, taken)
	if wins != 1 || taken != attempts-1 {
		t.Fatalf("wins = %d, taken = %d; want exactly 1 and %d", wins, taken, attempts-1)
	}
	if err := r.Release(context.Background(), winner); err != nil {
		t.Fatal(err)
	}
}

func TestIntegrationReleaseKeepsOtherHoldsSeat(t *testing.T) {
	r := newTestRedis(t)
	show := testShow()
	ctx := context.Background()

	owner := Hold{ID: "hold-owner", UserID: "u1", ShowID: show, Seats: []string{"B1", "B2"}}
	if err := r.Create(ctx, owner); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = r.Release(context.Background(), owner) })

	// An old, expired hold that once had B1 tries to release it: nothing happens.
	stale := Hold{ID: "hold-stale", ShowID: show, Seats: []string{"B1"}}
	if err := r.Release(ctx, stale); err != nil {
		t.Fatal(err)
	}
	holders, err := r.Holders(ctx, show, []string{"B1", "B2", "B3"})
	if err != nil {
		t.Fatal(err)
	}
	if holders[0] != "hold-owner" || holders[1] != "hold-owner" || holders[2] != "" {
		t.Fatalf("holders = %v, want [hold-owner hold-owner \"\"]", holders)
	}

	got, err := r.Get(ctx, owner.ID)
	if err != nil || got.UserID != "u1" || len(got.Seats) != 2 {
		t.Fatalf("Get = %+v, %v", got, err)
	}
	if err := r.Release(ctx, owner); err != nil {
		t.Fatal(err)
	}
	if _, err := r.Get(ctx, owner.ID); !errors.Is(err, ErrNotFound) {
		t.Errorf("after release: err = %v, want ErrNotFound", err)
	}
}

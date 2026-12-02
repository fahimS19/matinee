package payment

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
	"time"
)

func testRequest() Request {
	return Request{
		IdempotencyKey: "booking-1", BookingID: "booking-1", UserID: "user-1",
		AmountCents: 80000, Currency: "BDT", CardNumber: "4111111111111111",
	}
}

// fastClient uses a short timeout so the test doesn't wait 2 s.
func fastClient(url string) *Client {
	c := New(url)
	c.http.Timeout = 100 * time.Millisecond
	c.backoff = 10 * time.Millisecond
	return c
}

func TestPayRetriesTimeoutWithSameKey(t *testing.T) {
	var mu sync.Mutex
	var keys, requestIDs []string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var req Request
		_ = json.NewDecoder(r.Body).Decode(&req)
		mu.Lock()
		keys = append(keys, req.IdempotencyKey)
		requestIDs = append(requestIDs, r.Header.Get("X-Request-ID"))
		first := len(keys) == 1
		mu.Unlock()
		if first {
			time.Sleep(300 * time.Millisecond) // longer than the client timeout
		}
		w.WriteHeader(http.StatusCreated)
		_ = json.NewEncoder(w).Encode(Result{PaymentID: "pay-1", Status: StatusApproved})
	}))
	defer srv.Close()

	result, err := fastClient(srv.URL).Pay(context.Background(), testRequest(), "req-1")
	if err != nil {
		t.Fatalf("Pay: %v", err)
	}
	if result.Status != StatusApproved || result.PaymentID != "pay-1" {
		t.Errorf("result = %+v", result)
	}

	mu.Lock()
	defer mu.Unlock()
	if len(keys) != 2 {
		t.Fatalf("payment-svc got %d requests, want 2 (first timed out, one retry)", len(keys))
	}
	if keys[0] != "booking-1" || keys[1] != keys[0] {
		t.Errorf("idempotency keys = %v, want the same key twice", keys)
	}
	if requestIDs[0] != "req-1" || requestIDs[1] != "req-1" {
		t.Errorf("X-Request-ID = %v, want req-1 on both", requestIDs)
	}
}

func TestPayUnreachable(t *testing.T) {
	srv := httptest.NewServer(http.NotFoundHandler())
	url := srv.URL
	srv.Close() // nothing listens on url any more

	_, err := fastClient(url).Pay(context.Background(), testRequest(), "req-1")
	if !errors.Is(err, ErrUnavailable) {
		t.Fatalf("err = %v, want ErrUnavailable", err)
	}
}

func TestPayServerErrorTwice(t *testing.T) {
	calls := 0
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		calls++
		w.WriteHeader(http.StatusInternalServerError)
	}))
	defer srv.Close()

	_, err := fastClient(srv.URL).Pay(context.Background(), testRequest(), "req-1")
	if !errors.Is(err, ErrUnavailable) {
		t.Fatalf("err = %v, want ErrUnavailable", err)
	}
	if calls != 2 {
		t.Errorf("calls = %d, want 2", calls)
	}
}

func TestPayClientErrorNotRetried(t *testing.T) {
	calls := 0
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		calls++
		w.WriteHeader(http.StatusConflict)
	}))
	defer srv.Close()

	_, err := fastClient(srv.URL).Pay(context.Background(), testRequest(), "req-1")
	if !errors.Is(err, ErrRejected) {
		t.Fatalf("err = %v, want ErrRejected", err)
	}
	if calls != 1 {
		t.Errorf("calls = %d, want 1 (a 4xx is not retried)", calls)
	}
}

func TestPayDeclined(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusCreated)
		_ = json.NewEncoder(w).Encode(Result{PaymentID: "pay-2", Status: StatusDeclined})
	}))
	defer srv.Close()

	result, err := fastClient(srv.URL).Pay(context.Background(), testRequest(), "req-1")
	if err != nil || result.Status != StatusDeclined {
		t.Fatalf("result = %+v, err = %v; want DECLINED, nil", result, err)
	}
}

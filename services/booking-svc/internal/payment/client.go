// Package payment calls payment-svc's POST /payments (ARCHITECTURE.md §2.4).
package payment

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"
)

// Payment statuses returned by payment-svc.
const (
	StatusApproved = "APPROVED"
	StatusDeclined = "DECLINED"
)

var (
	// ErrUnavailable means payment-svc could not be reached, timed out or
	// answered 5xx, also on the retry. The payment may still have happened.
	ErrUnavailable = errors.New("payment-svc unavailable")
	// ErrRejected means payment-svc refused the request (4xx, e.g. 400 or
	// 409 IDEMPOTENCY_CONFLICT). Retrying the same request cannot help.
	ErrRejected = errors.New("payment rejected the request")
)

// Request is the body of POST /payments. CardNumber goes only here: it is
// never stored or logged by booking-svc.
type Request struct {
	IdempotencyKey string `json:"idempotencyKey"`
	BookingID      string `json:"bookingId"`
	UserID         string `json:"userId"`
	AmountCents    int64  `json:"amountCents"`
	Currency       string `json:"currency"`
	CardNumber     string `json:"cardNumber"`
}

// Result is payment-svc's answer for a new (201) or repeated (200) key.
type Result struct {
	PaymentID string `json:"paymentId"`
	Status    string `json:"status"`
}

// Client calls payment-svc over HTTP.
type Client struct {
	baseURL string
	http    *http.Client
	backoff time.Duration // wait before the one retry
}

// New returns a client with the 2 s timeout and one retry of §2.2.
func New(baseURL string) *Client {
	return &Client{
		baseURL: strings.TrimRight(baseURL, "/"),
		http:    &http.Client{Timeout: 2 * time.Second},
		backoff: 200 * time.Millisecond,
	}
}

// Pay sends the payment. On a network error, timeout or 5xx it retries once
// with exactly the same body: the idempotency key makes the retry safe, since
// payment-svc returns the stored result for a key it already knows.
func (c *Client) Pay(ctx context.Context, req Request, requestID string) (Result, error) {
	body, err := json.Marshal(req)
	if err != nil {
		return Result{}, err
	}

	var lastErr error
	for attempt := 0; attempt < 2; attempt++ {
		if attempt > 0 {
			select {
			case <-time.After(c.backoff):
			case <-ctx.Done():
				return Result{}, fmt.Errorf("%w: %v", ErrUnavailable, ctx.Err())
			}
		}
		result, retry, err := c.payOnce(ctx, body, requestID)
		if !retry {
			return result, err
		}
		lastErr = err
	}
	return Result{}, fmt.Errorf("%w: %v", ErrUnavailable, lastErr)
}

// payOnce makes one request. retry says whether trying again could help.
// Errors never include the request body, so the card number can't leak into logs.
func (c *Client) payOnce(ctx context.Context, body []byte, requestID string) (result Result, retry bool, err error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.baseURL+"/payments", bytes.NewReader(body))
	if err != nil {
		return Result{}, false, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-Request-ID", requestID)

	resp, err := c.http.Do(req)
	if err != nil {
		return Result{}, true, err
	}
	defer resp.Body.Close()

	switch {
	case resp.StatusCode == http.StatusCreated || resp.StatusCode == http.StatusOK:
		if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
			return Result{}, true, fmt.Errorf("decode payment: %w", err)
		}
		if result.Status != StatusApproved && result.Status != StatusDeclined {
			return Result{}, false, fmt.Errorf("%w: unknown status %q", ErrRejected, result.Status)
		}
		return result, false, nil
	case resp.StatusCode >= 500:
		return Result{}, true, fmt.Errorf("payment-svc status %d", resp.StatusCode)
	default:
		return Result{}, false, fmt.Errorf("%w: status %d", ErrRejected, resp.StatusCode)
	}
}

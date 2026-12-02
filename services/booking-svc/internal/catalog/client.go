// Package catalog calls catalog-svc's GET /api/catalog/shows/{showId} (ARCHITECTURE.md §2.4).
package catalog

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"strings"
	"time"
)

var (
	// ErrShowNotFound means catalog-svc answered 404 for the show.
	ErrShowNotFound = errors.New("show not found")
	// ErrUnavailable means catalog-svc could not be reached or answered with
	// an error, even after the retry.
	ErrUnavailable = errors.New("catalog-svc unavailable")
)

// Show is the part of catalog-svc's show view that booking-svc needs.
type Show struct {
	ID         string    `json:"id"`
	MovieID    string    `json:"movieId"`
	MovieTitle string    `json:"movieTitle"`
	StartsAt   time.Time `json:"startsAt"`
	PriceCents int64     `json:"priceCents"`
	Currency   string    `json:"currency"`
	Layout     Layout    `json:"layout"`
}

// Layout is the hall's seat grid: rows A, B, … and seats 1…SeatsPerRow.
type Layout struct {
	Rows        int `json:"rows"`
	SeatsPerRow int `json:"seatsPerRow"`
}

// Client calls catalog-svc over HTTP.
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

// GetShow returns the show. A GET is safe to repeat, so a network error,
// timeout or 5xx is retried once.
func (c *Client) GetShow(ctx context.Context, showID, requestID string) (Show, error) {
	var lastErr error
	for attempt := 0; attempt < 2; attempt++ {
		if attempt > 0 {
			select {
			case <-time.After(c.backoff):
			case <-ctx.Done():
				return Show{}, ErrUnavailable
			}
		}
		show, retry, err := c.getShowOnce(ctx, showID, requestID)
		if !retry {
			return show, err
		}
		lastErr = err
	}
	return Show{}, fmt.Errorf("%w: %v", ErrUnavailable, lastErr)
}

// getShowOnce makes one request. retry says whether trying again could help.
func (c *Client) getShowOnce(ctx context.Context, showID, requestID string) (show Show, retry bool, err error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet,
		c.baseURL+"/api/catalog/shows/"+url.PathEscape(showID), nil)
	if err != nil {
		return Show{}, false, err
	}
	req.Header.Set("X-Request-ID", requestID)

	resp, err := c.http.Do(req)
	if err != nil {
		return Show{}, true, err
	}
	defer resp.Body.Close()

	switch {
	case resp.StatusCode == http.StatusOK:
		if err := json.NewDecoder(resp.Body).Decode(&show); err != nil {
			return Show{}, true, fmt.Errorf("decode show: %w", err)
		}
		return show, false, nil
	case resp.StatusCode == http.StatusNotFound:
		return Show{}, false, ErrShowNotFound
	case resp.StatusCode >= 500:
		return Show{}, true, fmt.Errorf("catalog-svc status %d", resp.StatusCode)
	default:
		return Show{}, false, fmt.Errorf("%w: catalog-svc status %d", ErrUnavailable, resp.StatusCode)
	}
}

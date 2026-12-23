package server

import (
	"encoding/json"
	"errors"
	"net/http"
	"sort"
	"strconv"
	"strings"

	"github.com/fahimS19/matinee/services/booking-svc/internal/auth"
	"github.com/fahimS19/matinee/services/booking-svc/internal/catalog"
)

const maxBodyBytes = 1 << 20 // 1 MiB is far more than any valid request

// caller returns the verified claims of the bearer token, or writes 401 and
// returns false. userId = sub, email = the email claim (ARCHITECTURE.md §2.3).
func (a *api) caller(w http.ResponseWriter, r *http.Request) (*auth.Claims, bool) {
	token, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
	if ok && token != "" {
		if claims, err := a.Tokens.Verify(token); err == nil {
			return claims, true
		}
	}
	writeError(w, http.StatusUnauthorized, "UNAUTHORIZED", "a valid bearer token is required")
	return nil, false
}

// decodeBody reads a JSON body into dst. On failure it writes a 400 and returns false.
// The body itself is never logged: it may contain a card number.
func decodeBody(w http.ResponseWriter, r *http.Request, dst any) bool {
	r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
	if err := json.NewDecoder(r.Body).Decode(dst); err != nil {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "body must be a JSON object")
		return false
	}
	return true
}

// writeCatalogError turns a catalog client error into 404 or 503.
func (a *api) writeCatalogError(w http.ResponseWriter, r *http.Request, err error) {
	if errors.Is(err, catalog.ErrShowNotFound) {
		writeError(w, http.StatusNotFound, "NOT_FOUND", "show not found")
		return
	}
	a.logger.Warn("catalog-svc call failed", "request_id", RequestID(r.Context()), "error", err)
	writeError(w, http.StatusServiceUnavailable, "DEPENDENCY_UNAVAILABLE", "catalog is unavailable, try again")
}

// writeDependencyError logs the cause and returns 503 DEPENDENCY_UNAVAILABLE.
// The seat map uses it for its PostgreSQL and Redis reads: they are plain
// lookups by show id, so when one fails the store did not answer (down or
// restarting), and the client should try again rather than see a 500.
func (a *api) writeDependencyError(w http.ResponseWriter, r *http.Request, what string, err error) {
	a.logger.Warn(what+" read failed", "request_id", RequestID(r.Context()), "error", err)
	writeError(w, http.StatusServiceUnavailable, "DEPENDENCY_UNAVAILABLE", what+" is unavailable, try again")
}

// allSeats lists every seat of a hall: rows A, B, … and numbers 1…SeatsPerRow,
// e.g. A1 … A10, B1 … H10. Rows past Z are ignored (seat ids are one letter).
func allSeats(l catalog.Layout) []string {
	rows := min(l.Rows, 26)
	seats := make([]string, 0, rows*l.SeatsPerRow)
	for row := 0; row < rows; row++ {
		letter := string(rune('A' + row))
		for n := 1; n <= l.SeatsPerRow; n++ {
			seats = append(seats, letter+strconv.Itoa(n))
		}
	}
	return seats
}

// sortSeats puts seats in hall order: by row letter, then by number, so A2
// comes before A10 (same letter: shorter id first, then alphabetical).
// Only call it with seat ids already checked against the hall (never empty).
func sortSeats(seats []string) {
	sort.Slice(seats, func(i, j int) bool {
		a, b := seats[i], seats[j]
		if a[0] != b[0] {
			return a[0] < b[0]
		}
		if len(a) != len(b) {
			return len(a) < len(b)
		}
		return a < b
	})
}

// isCardNumber reports whether s is 13–19 digits, the format payment-svc accepts.
func isCardNumber(s string) bool {
	if len(s) < 13 || len(s) > 19 {
		return false
	}
	for _, c := range s {
		if c < '0' || c > '9' {
			return false
		}
	}
	return true
}

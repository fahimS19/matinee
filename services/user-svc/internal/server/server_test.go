package server

import (
	"context"
	"crypto/rand"
	"crypto/rsa"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strconv"
	"sync"
	"testing"
	"time"

	"github.com/fahimS19/matinee/services/user-svc/internal/auth"
	"github.com/fahimS19/matinee/services/user-svc/internal/store"
)

// fakeStore keeps users in a map, so handlers can be tested without PostgreSQL.
type fakeStore struct {
	mu      sync.Mutex
	byEmail map[string]store.User
	pingErr error
}

func newFakeStore() *fakeStore {
	return &fakeStore{byEmail: map[string]store.User{}}
}

func (f *fakeStore) CreateUser(_ context.Context, email, name, hash string) (store.User, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if _, taken := f.byEmail[email]; taken {
		return store.User{}, store.ErrEmailTaken
	}
	u := store.User{
		ID:           "00000000-0000-4000-8000-" + leftPad(len(f.byEmail)+1),
		Email:        email,
		Name:         name,
		PasswordHash: hash,
		CreatedAt:    time.Now().UTC(),
	}
	f.byEmail[email] = u
	return u, nil
}

func (f *fakeStore) UserByEmail(_ context.Context, email string) (store.User, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if u, ok := f.byEmail[email]; ok {
		return u, nil
	}
	return store.User{}, store.ErrNotFound
}

func (f *fakeStore) UserByID(_ context.Context, id string) (store.User, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, u := range f.byEmail {
		if u.ID == id {
			return u, nil
		}
	}
	return store.User{}, store.ErrNotFound
}

func (f *fakeStore) Ping(context.Context) error { return f.pingErr }

// leftPad formats n as the 12-digit last group of a UUID.
func leftPad(n int) string {
	s := strconv.Itoa(n)
	for len(s) < 12 {
		s = "0" + s
	}
	return s
}

// newTestHandler returns the handler with a fake store and a fresh key pair.
func newTestHandler(t *testing.T) (http.Handler, *fakeStore) {
	t.Helper()
	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatalf("generate key: %v", err)
	}
	users := newFakeStore()
	logger := slog.New(slog.NewJSONHandler(io.Discard, nil)) // discard logs in tests
	return New(logger, Deps{Users: users, Tokens: auth.NewTokens(key, &key.PublicKey)}), users
}

func TestHealthz(t *testing.T) {
	handler, _ := newTestHandler(t)

	req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
	req.Header.Set("X-Request-ID", "test-123")
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("status = %d, want %d", rec.Code, http.StatusOK)
	}
	var body map[string]string
	if err := json.NewDecoder(rec.Body).Decode(&body); err != nil {
		t.Fatalf("body is not JSON: %v", err)
	}
	if body["status"] != "ok" {
		t.Errorf(`body["status"] = %q, want "ok"`, body["status"])
	}
	if got := rec.Header().Get("X-Request-ID"); got != "test-123" {
		t.Errorf("X-Request-ID = %q, want %q (echoed from the request)", got, "test-123")
	}
}

func TestReadyz(t *testing.T) {
	handler, users := newTestHandler(t)

	rec := httptest.NewRecorder()
	handler.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/readyz", nil))
	if rec.Code != http.StatusOK {
		t.Errorf("database up: status = %d, want 200", rec.Code)
	}

	users.pingErr = errors.New("connection refused")
	rec = httptest.NewRecorder()
	handler.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/readyz", nil))
	if rec.Code != http.StatusServiceUnavailable {
		t.Errorf("database down: status = %d, want 503", rec.Code)
	}
}

package server

import (
	"encoding/json"
	"errors"
	"net/http"
	"net/mail"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/fahimS19/matinee/services/user-svc/internal/auth"
	"github.com/fahimS19/matinee/services/user-svc/internal/store"
)

const (
	maxBodyBytes      = 1 << 20 // 1 MiB is far more than any valid request
	maxEmailLength    = 254
	minPasswordLength = 8
	maxPasswordBytes  = 72 // bcrypt only accepts up to 72 bytes
	maxNameLength     = 100

	invalidCredentialsMsg = "email or password is wrong"
)

// dummyHash is compared against when the email is unknown, so a login for an
// unknown email takes as long as one with a wrong password.
var dummyHash, _ = auth.HashPassword("dummy-password-for-timing")

type registerRequest struct {
	Email    string `json:"email"`
	Password string `json:"password"`
	Name     string `json:"name"`
}

type loginRequest struct {
	Email    string `json:"email"`
	Password string `json:"password"`
}

// register handles POST /api/users/register.
func (a *api) register(w http.ResponseWriter, r *http.Request) {
	var req registerRequest
	if !decodeBody(w, r, &req) {
		return
	}
	email, ok := normalizeEmail(req.Email)
	if !ok {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "email is not a valid address")
		return
	}
	if utf8.RuneCountInString(req.Password) < minPasswordLength {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "password must be at least 8 characters")
		return
	}
	if len(req.Password) > maxPasswordBytes {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "password must be at most 72 bytes")
		return
	}
	name := strings.TrimSpace(req.Name)
	if name == "" || utf8.RuneCountInString(name) > maxNameLength {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "name is required (at most 100 characters)")
		return
	}

	hash, err := auth.HashPassword(req.Password)
	if err != nil {
		a.internalError(w, r, "hash password", err)
		return
	}
	user, err := a.users.CreateUser(r.Context(), email, name, hash)
	if errors.Is(err, store.ErrEmailTaken) {
		writeError(w, http.StatusConflict, "EMAIL_TAKEN", "email is already registered")
		return
	}
	if err != nil {
		a.internalError(w, r, "create user", err)
		return
	}
	writeJSON(w, http.StatusCreated, map[string]string{"id": user.ID, "email": user.Email})
}

// login handles POST /api/users/login.
func (a *api) login(w http.ResponseWriter, r *http.Request) {
	var req loginRequest
	if !decodeBody(w, r, &req) {
		return
	}
	email := strings.ToLower(strings.TrimSpace(req.Email))

	user, err := a.users.UserByEmail(r.Context(), email)
	if errors.Is(err, store.ErrNotFound) {
		auth.CheckPassword(dummyHash, req.Password) // same work as a wrong password; result ignored
		writeError(w, http.StatusUnauthorized, "INVALID_CREDENTIALS", invalidCredentialsMsg)
		return
	}
	if err != nil {
		a.internalError(w, r, "find user", err)
		return
	}
	if !auth.CheckPassword(user.PasswordHash, req.Password) {
		writeError(w, http.StatusUnauthorized, "INVALID_CREDENTIALS", invalidCredentialsMsg)
		return
	}

	token, expiresAt, err := a.tokens.Issue(user.ID, user.Email)
	if err != nil {
		a.internalError(w, r, "issue token", err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{
		"token":     token,
		"expiresAt": expiresAt.Format(time.RFC3339),
	})
}

// me handles GET /api/users/me: the caller's own profile.
func (a *api) me(w http.ResponseWriter, r *http.Request) {
	token, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
	if !ok || token == "" {
		writeError(w, http.StatusUnauthorized, "UNAUTHORIZED", "a valid bearer token is required")
		return
	}
	claims, err := a.tokens.Verify(token)
	if err != nil {
		writeError(w, http.StatusUnauthorized, "UNAUTHORIZED", "a valid bearer token is required")
		return
	}

	user, err := a.users.UserByID(r.Context(), claims.Subject)
	if errors.Is(err, store.ErrNotFound) {
		// Valid token, but the user no longer exists.
		writeError(w, http.StatusUnauthorized, "UNAUTHORIZED", "a valid bearer token is required")
		return
	}
	if err != nil {
		a.internalError(w, r, "find user", err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{
		"id":        user.ID,
		"email":     user.Email,
		"name":      user.Name,
		"createdAt": user.CreatedAt.UTC().Format(time.RFC3339),
	})
}

// decodeBody reads a JSON body into dst. On failure it writes a 400 and returns false.
func decodeBody(w http.ResponseWriter, r *http.Request, dst any) bool {
	r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
	if err := json.NewDecoder(r.Body).Decode(dst); err != nil {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "body must be a JSON object")
		return false
	}
	return true
}

// normalizeEmail trims and lowercases email and checks it is a bare address
// like "ana@example.com" (not "Ana <ana@example.com>").
func normalizeEmail(raw string) (string, bool) {
	email := strings.ToLower(strings.TrimSpace(raw))
	if email == "" || len(email) > maxEmailLength {
		return "", false
	}
	addr, err := mail.ParseAddress(email)
	if err != nil || addr.Address != email {
		return "", false
	}
	return email, true
}

// internalError logs the cause (never request bodies, passwords, hashes or
// tokens) and returns a generic 500.
func (a *api) internalError(w http.ResponseWriter, r *http.Request, action string, err error) {
	a.logger.Error(action+" failed", "request_id", RequestID(r.Context()), "error", err)
	writeError(w, http.StatusInternalServerError, "INTERNAL", "something went wrong")
}

package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

// do sends a request and returns the status and the decoded JSON body.
func do(t *testing.T, h http.Handler, method, path, body, token string) (int, map[string]any) {
	t.Helper()
	req := httptest.NewRequest(method, path, strings.NewReader(body))
	if token != "" {
		req.Header.Set("Authorization", "Bearer "+token)
	}
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)

	var out map[string]any
	if err := json.NewDecoder(rec.Body).Decode(&out); err != nil {
		t.Fatalf("%s %s: body is not JSON: %v", method, path, err)
	}
	return rec.Code, out
}

// errorCode returns error.code from an error response ("" if absent).
func errorCode(body map[string]any) string {
	e, _ := body["error"].(map[string]any)
	code, _ := e["code"].(string)
	return code
}

const validUser = `{"email":"  Ana@Example.COM ","password":"s3cret-pass","name":"Ana"}`

func TestRegister(t *testing.T) {
	h, _ := newTestHandler(t)

	status, body := do(t, h, http.MethodPost, "/api/users/register", validUser, "")
	if status != http.StatusCreated {
		t.Fatalf("status = %d, want 201 (body %v)", status, body)
	}
	if body["email"] != "ana@example.com" {
		t.Errorf("email = %v, want trimmed and lowercased", body["email"])
	}
	if body["id"] == "" || body["id"] == nil {
		t.Error("id missing")
	}
	if _, leaked := body["password_hash"]; leaked {
		t.Error("response contains the password hash")
	}
}

func TestRegisterDuplicateEmail(t *testing.T) {
	h, _ := newTestHandler(t)
	do(t, h, http.MethodPost, "/api/users/register", validUser, "")

	// Same address with different case: still a duplicate.
	status, body := do(t, h, http.MethodPost, "/api/users/register",
		`{"email":"ANA@example.com","password":"another-pass","name":"Ana 2"}`, "")
	if status != http.StatusConflict || errorCode(body) != "EMAIL_TAKEN" {
		t.Errorf("got %d %q, want 409 EMAIL_TAKEN", status, errorCode(body))
	}
}

func TestRegisterBadInput(t *testing.T) {
	h, _ := newTestHandler(t)
	cases := map[string]string{
		"not JSON":        `not json`,
		"missing email":   `{"password":"s3cret-pass","name":"Ana"}`,
		"bad email":       `{"email":"ana-at-example.com","password":"s3cret-pass","name":"Ana"}`,
		"display name":    `{"email":"Ana <ana@example.com>","password":"s3cret-pass","name":"Ana"}`,
		"short password":  `{"email":"ana@example.com","password":"short","name":"Ana"}`,
		"long password":   `{"email":"ana@example.com","password":"` + strings.Repeat("x", 73) + `","name":"Ana"}`,
		"empty name":      `{"email":"ana@example.com","password":"s3cret-pass","name":"   "}`,
		"name not string": `{"email":"ana@example.com","password":"s3cret-pass","name":5}`,
	}
	for name, body := range cases {
		t.Run(name, func(t *testing.T) {
			status, resp := do(t, h, http.MethodPost, "/api/users/register", body, "")
			if status != http.StatusBadRequest || errorCode(resp) != "VALIDATION_ERROR" {
				t.Errorf("got %d %q, want 400 VALIDATION_ERROR", status, errorCode(resp))
			}
		})
	}
}

func TestLogin(t *testing.T) {
	h, _ := newTestHandler(t)
	do(t, h, http.MethodPost, "/api/users/register", validUser, "")

	status, body := do(t, h, http.MethodPost, "/api/users/login",
		`{"email":"ANA@example.com","password":"s3cret-pass"}`, "")
	if status != http.StatusOK {
		t.Fatalf("status = %d, want 200 (body %v)", status, body)
	}
	if token, _ := body["token"].(string); strings.Count(token, ".") != 2 {
		t.Errorf("token = %q, want a JWT (three dot-separated parts)", token)
	}
	if body["expiresAt"] == nil {
		t.Error("expiresAt missing")
	}
}

func TestLoginRejected(t *testing.T) {
	h, _ := newTestHandler(t)
	do(t, h, http.MethodPost, "/api/users/register", validUser, "")

	wrongStatus, wrongBody := do(t, h, http.MethodPost, "/api/users/login",
		`{"email":"ana@example.com","password":"wrong-pass"}`, "")
	unknownStatus, unknownBody := do(t, h, http.MethodPost, "/api/users/login",
		`{"email":"nobody@example.com","password":"s3cret-pass"}`, "")

	if wrongStatus != http.StatusUnauthorized || errorCode(wrongBody) != "INVALID_CREDENTIALS" {
		t.Errorf("wrong password: got %d %q, want 401 INVALID_CREDENTIALS", wrongStatus, errorCode(wrongBody))
	}
	if unknownStatus != http.StatusUnauthorized || errorCode(unknownBody) != "INVALID_CREDENTIALS" {
		t.Errorf("unknown email: got %d %q, want 401 INVALID_CREDENTIALS", unknownStatus, errorCode(unknownBody))
	}
	// Identical bodies, so a caller cannot tell which emails exist.
	if a, b := mustJSON(t, wrongBody), mustJSON(t, unknownBody); a != b {
		t.Errorf("responses differ: %s vs %s", a, b)
	}
}

func TestMe(t *testing.T) {
	h, _ := newTestHandler(t)
	do(t, h, http.MethodPost, "/api/users/register", validUser, "")
	_, login := do(t, h, http.MethodPost, "/api/users/login",
		`{"email":"ana@example.com","password":"s3cret-pass"}`, "")
	token, _ := login["token"].(string)

	status, body := do(t, h, http.MethodGet, "/api/users/me", "", token)
	if status != http.StatusOK {
		t.Fatalf("with token: status = %d, want 200 (body %v)", status, body)
	}
	if body["email"] != "ana@example.com" || body["name"] != "Ana" || body["id"] == nil || body["createdAt"] == nil {
		t.Errorf("body = %v, want id, email, name, createdAt", body)
	}

	for name, tok := range map[string]string{"no token": "", "garbage token": "not.a.jwt"} {
		status, body := do(t, h, http.MethodGet, "/api/users/me", "", tok)
		if status != http.StatusUnauthorized || errorCode(body) != "UNAUTHORIZED" {
			t.Errorf("%s: got %d %q, want 401 UNAUTHORIZED", name, status, errorCode(body))
		}
	}
}

func mustJSON(t *testing.T, v any) string {
	t.Helper()
	b, err := json.Marshal(v)
	if err != nil {
		t.Fatal(err)
	}
	return string(b)
}

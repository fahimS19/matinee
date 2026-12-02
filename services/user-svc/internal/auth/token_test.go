package auth

import (
	"crypto/rand"
	"crypto/rsa"
	"testing"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

func newTestTokens(t *testing.T) *Tokens {
	t.Helper()
	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatalf("generate key: %v", err)
	}
	return NewTokens(key, &key.PublicKey)
}

func TestIssueThenVerify(t *testing.T) {
	tokens := newTestTokens(t)

	token, expiresAt, err := tokens.Issue("user-1", "ana@example.com")
	if err != nil {
		t.Fatalf("Issue: %v", err)
	}
	if d := time.Until(expiresAt); d < 59*time.Minute || d > 61*time.Minute {
		t.Errorf("expiresAt is %v from now, want about 60 min", d)
	}

	claims, err := tokens.Verify(token)
	if err != nil {
		t.Fatalf("Verify: %v", err)
	}
	if claims.Subject != "user-1" || claims.Email != "ana@example.com" || claims.Issuer != Issuer {
		t.Errorf("claims = sub %q email %q iss %q", claims.Subject, claims.Email, claims.Issuer)
	}
}

func TestVerifyRejectsExpiredToken(t *testing.T) {
	tokens := newTestTokens(t)
	tokens.now = func() time.Time { return time.Now().Add(-2 * time.Hour) } // issue in the past
	token, _, err := tokens.Issue("user-1", "ana@example.com")
	if err != nil {
		t.Fatalf("Issue: %v", err)
	}

	tokens.now = time.Now
	if _, err := tokens.Verify(token); err == nil {
		t.Fatal("Verify accepted a token that expired an hour ago")
	}
}

func TestVerifyRejectsOtherKey(t *testing.T) {
	signer := newTestTokens(t)
	verifier := newTestTokens(t) // different key pair
	token, _, err := signer.Issue("user-1", "ana@example.com")
	if err != nil {
		t.Fatalf("Issue: %v", err)
	}
	if _, err := verifier.Verify(token); err == nil {
		t.Fatal("Verify accepted a token signed with a different key")
	}
}

func TestVerifyRejectsOtherAlgorithms(t *testing.T) {
	tokens := newTestTokens(t)
	claims := Claims{RegisteredClaims: jwt.RegisteredClaims{
		Subject:   "user-1",
		Issuer:    Issuer,
		ExpiresAt: jwt.NewNumericDate(time.Now().Add(time.Hour)),
	}}

	hs, err := jwt.NewWithClaims(jwt.SigningMethodHS256, claims).SignedString([]byte("guess"))
	if err != nil {
		t.Fatalf("sign HS256: %v", err)
	}
	none, err := jwt.NewWithClaims(jwt.SigningMethodNone, claims).SignedString(jwt.UnsafeAllowNoneSignatureType)
	if err != nil {
		t.Fatalf("sign none: %v", err)
	}

	for name, token := range map[string]string{"HS256": hs, "none": none} {
		if _, err := tokens.Verify(token); err == nil {
			t.Errorf("Verify accepted an %s token", name)
		}
	}
}

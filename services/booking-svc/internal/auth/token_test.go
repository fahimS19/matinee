package auth

import (
	"crypto/rand"
	"crypto/rsa"
	"testing"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

func sign(t *testing.T, key *rsa.PrivateKey, method jwt.SigningMethod, claims Claims) string {
	t.Helper()
	signed, err := jwt.NewWithClaims(method, claims).SignedString(key)
	if err != nil {
		t.Fatalf("sign: %v", err)
	}
	return signed
}

func validClaims(now time.Time) Claims {
	return Claims{
		Email: "ana@example.com",
		RegisteredClaims: jwt.RegisteredClaims{
			Subject:   "user-1",
			Issuer:    Issuer,
			IssuedAt:  jwt.NewNumericDate(now),
			ExpiresAt: jwt.NewNumericDate(now.Add(time.Hour)),
		},
	}
}

func TestVerify(t *testing.T) {
	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatal(err)
	}
	other, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatal(err)
	}
	v := NewVerifier(&key.PublicKey)
	now := time.Now()

	claims, err := v.Verify(sign(t, key, jwt.SigningMethodRS256, validClaims(now)))
	if err != nil {
		t.Fatalf("valid token rejected: %v", err)
	}
	if claims.Subject != "user-1" || claims.Email != "ana@example.com" {
		t.Errorf("claims = %+v", claims)
	}

	expired := validClaims(now.Add(-2 * time.Hour))
	wrongIssuer := validClaims(now)
	wrongIssuer.Issuer = "someone-else"

	bad := map[string]string{
		"expired":      sign(t, key, jwt.SigningMethodRS256, expired),
		"wrong issuer": sign(t, key, jwt.SigningMethodRS256, wrongIssuer),
		"other key":    sign(t, other, jwt.SigningMethodRS256, validClaims(now)),
		"garbage":      "not-a-token",
	}
	for name, token := range bad {
		if _, err := v.Verify(token); err == nil {
			t.Errorf("%s: token accepted, want error", name)
		}
	}
}

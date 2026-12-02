// Package auth verifies the RS256 tokens signed by user-svc (ARCHITECTURE.md §2.3, ADR-008).
// booking-svc only has the public key: it can check tokens but never issue them.
package auth

import (
	"crypto/rsa"
	"fmt"
	"os"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

// Issuer is the "iss" claim user-svc puts into every token.
const Issuer = "matinee-user-svc"

// Claims is the token payload: sub (user id), email, iat, exp, iss.
type Claims struct {
	Email string `json:"email"`
	jwt.RegisteredClaims
}

// Verifier checks token signatures with user-svc's public key.
type Verifier struct {
	public *rsa.PublicKey
	now    func() time.Time // replaced in tests
}

// NewVerifier builds a Verifier from a parsed public key.
func NewVerifier(public *rsa.PublicKey) *Verifier {
	return &Verifier{public: public, now: time.Now}
}

// LoadVerifier reads the PEM public key file. A missing or invalid file is an
// error, so the service stops at startup instead of rejecting every request.
func LoadVerifier(publicKeyFile string) (*Verifier, error) {
	publicPEM, err := os.ReadFile(publicKeyFile)
	if err != nil {
		return nil, fmt.Errorf("read public key: %w", err)
	}
	public, err := jwt.ParseRSAPublicKeyFromPEM(publicPEM)
	if err != nil {
		return nil, fmt.Errorf("parse public key: %w", err)
	}
	return NewVerifier(public), nil
}

// Verify checks the signature, algorithm, issuer and expiry and returns the claims.
func (v *Verifier) Verify(token string) (*Claims, error) {
	claims := &Claims{}
	_, err := jwt.ParseWithClaims(token, claims,
		func(*jwt.Token) (any, error) { return v.public, nil },
		// Only RS256: stops "alg: none" and HS256-with-the-public-key tricks.
		jwt.WithValidMethods([]string{jwt.SigningMethodRS256.Alg()}),
		jwt.WithIssuer(Issuer),
		jwt.WithExpirationRequired(),
		jwt.WithTimeFunc(v.now),
	)
	if err != nil {
		return nil, err
	}
	if claims.Subject == "" {
		return nil, fmt.Errorf("token has no subject")
	}
	return claims, nil
}

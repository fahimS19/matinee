package auth

import (
	"crypto/rsa"
	"fmt"
	"os"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

const (
	// Issuer is the "iss" claim of every token (ARCHITECTURE.md §2.3).
	Issuer = "matinee-user-svc"
	// TokenTTL is how long a token is valid.
	TokenTTL = 60 * time.Minute
)

// Claims is the token payload: sub, email, iat, exp, iss.
type Claims struct {
	Email string `json:"email"`
	jwt.RegisteredClaims
}

// Tokens signs tokens with the private key and verifies them with the public key.
type Tokens struct {
	private *rsa.PrivateKey
	public  *rsa.PublicKey
	now     func() time.Time // replaced in tests to make tokens that are already expired
}

// NewTokens builds Tokens from parsed keys.
func NewTokens(private *rsa.PrivateKey, public *rsa.PublicKey) *Tokens {
	return &Tokens{private: private, public: public, now: time.Now}
}

// LoadTokens reads both PEM key files. A missing or invalid file is an error,
// so the service stops at startup instead of failing on the first login.
func LoadTokens(privateKeyFile, publicKeyFile string) (*Tokens, error) {
	privatePEM, err := os.ReadFile(privateKeyFile)
	if err != nil {
		return nil, fmt.Errorf("read private key: %w", err)
	}
	private, err := jwt.ParseRSAPrivateKeyFromPEM(privatePEM)
	if err != nil {
		return nil, fmt.Errorf("parse private key: %w", err)
	}
	publicPEM, err := os.ReadFile(publicKeyFile)
	if err != nil {
		return nil, fmt.Errorf("read public key: %w", err)
	}
	public, err := jwt.ParseRSAPublicKeyFromPEM(publicPEM)
	if err != nil {
		return nil, fmt.Errorf("parse public key: %w", err)
	}
	return NewTokens(private, public), nil
}

// Issue returns a signed token for the user and the moment it expires.
func (t *Tokens) Issue(userID, email string) (string, time.Time, error) {
	now := t.now().UTC()
	expiresAt := now.Add(TokenTTL)
	claims := Claims{
		Email: email,
		RegisteredClaims: jwt.RegisteredClaims{
			Subject:   userID,
			Issuer:    Issuer,
			IssuedAt:  jwt.NewNumericDate(now),
			ExpiresAt: jwt.NewNumericDate(expiresAt),
		},
	}
	signed, err := jwt.NewWithClaims(jwt.SigningMethodRS256, claims).SignedString(t.private)
	if err != nil {
		return "", time.Time{}, err
	}
	return signed, expiresAt, nil
}

// Verify checks the signature, algorithm, issuer and expiry and returns the claims.
func (t *Tokens) Verify(token string) (*Claims, error) {
	claims := &Claims{}
	_, err := jwt.ParseWithClaims(token, claims,
		func(*jwt.Token) (any, error) { return t.public, nil },
		// Only RS256: stops "alg: none" and HS256-with-the-public-key tricks.
		jwt.WithValidMethods([]string{jwt.SigningMethodRS256.Alg()}),
		jwt.WithIssuer(Issuer),
		jwt.WithExpirationRequired(),
		jwt.WithTimeFunc(t.now),
	)
	if err != nil {
		return nil, err
	}
	return claims, nil
}

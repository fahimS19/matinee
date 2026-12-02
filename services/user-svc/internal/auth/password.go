// Package auth hashes passwords and issues and verifies the RS256 JWTs
// described in ARCHITECTURE.md §2.3.
package auth

import "golang.org/x/crypto/bcrypt"

// HashPassword returns the bcrypt hash of password (cost 10, the library default).
// bcrypt rejects passwords longer than 72 bytes; callers validate the length first.
func HashPassword(password string) (string, error) {
	hash, err := bcrypt.GenerateFromPassword([]byte(password), bcrypt.DefaultCost)
	if err != nil {
		return "", err
	}
	return string(hash), nil
}

// CheckPassword reports whether password matches the stored bcrypt hash.
func CheckPassword(hash, password string) bool {
	return bcrypt.CompareHashAndPassword([]byte(hash), []byte(password)) == nil
}

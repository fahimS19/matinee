package auth

import "testing"

func TestHashAndCheckPassword(t *testing.T) {
	hash, err := HashPassword("correct-horse")
	if err != nil {
		t.Fatalf("HashPassword: %v", err)
	}
	if hash == "correct-horse" {
		t.Fatal("hash equals the plain password")
	}
	if !CheckPassword(hash, "correct-horse") {
		t.Error("CheckPassword(right password) = false, want true")
	}
	if CheckPassword(hash, "wrong-horse") {
		t.Error("CheckPassword(wrong password) = true, want false")
	}
}

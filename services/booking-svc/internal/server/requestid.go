package server

import (
	"crypto/rand"
	"fmt"
)

// newUUID returns a random UUID (version 4), used for request, hold and event ids, e.g. "3f1c9b2e-8a4d-4c1e-9f00-1b2c3d4e5f60".
// The standard library has no UUID package, and these few lines avoid a dependency.
func newUUID() string {
	var b [16]byte
	_, _ = rand.Read(b[:])      // crypto/rand.Read never returns an error (Go 1.24+)
	b[6] = (b[6] & 0x0f) | 0x40 // version 4
	b[8] = (b[8] & 0x3f) | 0x80 // RFC 4122 variant
	return fmt.Sprintf("%x-%x-%x-%x-%x", b[0:4], b[4:6], b[6:8], b[8:10], b[10:16])
}

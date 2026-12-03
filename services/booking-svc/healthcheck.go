package main

import (
	"fmt"
	"net/http"
	"time"
)

// runHealthcheck is the "healthcheck" subcommand: `booking-svc healthcheck`.
// The distroless image has no shell, curl or wget, so Docker's HEALTHCHECK
// runs the binary itself, which asks the running server for /readyz.
// Kubernetes does not use this; it probes /readyz over HTTP directly.
func runHealthcheck(port string) int {
	if err := checkReady("http://127.0.0.1:" + port + "/readyz"); err != nil {
		fmt.Println(err)
		return 1
	}
	return 0
}

// checkReady returns nil only for a 200 answer within 2 seconds.
func checkReady(url string) error {
	client := http.Client{Timeout: 2 * time.Second}
	resp, err := client.Get(url)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("not ready: status %d", resp.StatusCode)
	}
	return nil
}

package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestCheckReady(t *testing.T) {
	status := http.StatusOK
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/readyz" {
			t.Errorf("path = %q, want /readyz", r.URL.Path)
		}
		w.WriteHeader(status)
	}))
	defer srv.Close()

	if err := checkReady(srv.URL + "/readyz"); err != nil {
		t.Fatalf("200: got error %v, want nil", err)
	}
	status = http.StatusServiceUnavailable
	if err := checkReady(srv.URL + "/readyz"); err == nil {
		t.Fatal("503: got nil, want an error")
	}
}

func TestCheckReadyNoServer(t *testing.T) {
	srv := httptest.NewServer(http.NotFoundHandler())
	url := srv.URL
	srv.Close() // nothing listens there any more
	if err := checkReady(url + "/readyz"); err == nil {
		t.Fatal("got nil, want a connection error")
	}
}

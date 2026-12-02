package server

import (
	"errors"
	"net/http"
	"slices"
	"strings"
	"time"

	"github.com/fahimS19/matinee/services/booking-svc/internal/holds"
)

const maxSeatsPerHold = 6

// Seat states in the seat map.
const (
	seatAvailable = "AVAILABLE"
	seatHeld      = "HELD"
	seatBooked    = "BOOKED"
)

type seatView struct {
	ID    string `json:"id"`
	State string `json:"state"`
}

// seatMap handles GET /api/booking/shows/{showId}/seats (public).
// State = all seats of the hall − booked seats (PostgreSQL) − held seats (Redis).
func (a *api) seatMap(w http.ResponseWriter, r *http.Request) {
	show, err := a.Catalog.GetShow(r.Context(), r.PathValue("showId"), RequestID(r.Context()))
	if err != nil {
		a.writeCatalogError(w, r, err)
		return
	}
	booked, err := a.Bookings.BookedSeats(r.Context(), show.ID)
	if err != nil {
		a.internalError(w, r, "read booked seats", err)
		return
	}
	seats := allSeats(show.Layout)
	holders, err := a.Holds.Holders(r.Context(), show.ID, seats) // one MGET for the whole hall
	if err != nil {
		a.internalError(w, r, "read held seats", err)
		return
	}

	views := make([]seatView, len(seats))
	for i, seat := range seats {
		state := seatAvailable
		switch {
		case slices.Contains(booked, seat):
			state = seatBooked
		case holders[i] != "":
			state = seatHeld
		}
		views[i] = seatView{ID: seat, State: state}
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"showId": show.ID,
		"layout": show.Layout,
		"seats":  views,
	})
}

type holdRequest struct {
	ShowID string   `json:"showId"`
	Seats  []string `json:"seats"`
}

// createHold handles POST /api/booking/holds.
func (a *api) createHold(w http.ResponseWriter, r *http.Request) {
	user, ok := a.caller(w, r)
	if !ok {
		return
	}
	var req holdRequest
	if !decodeBody(w, r, &req) {
		return
	}
	showID := strings.TrimSpace(req.ShowID)
	if showID == "" {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "showId is required")
		return
	}
	if len(req.Seats) < 1 || len(req.Seats) > maxSeatsPerHold {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "seats must list 1 to 6 seats")
		return
	}
	seen := map[string]bool{}
	for _, seat := range req.Seats {
		if seen[seat] {
			writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "seats must not repeat")
			return
		}
		seen[seat] = true
	}

	show, err := a.Catalog.GetShow(r.Context(), showID, RequestID(r.Context()))
	if err != nil {
		a.writeCatalogError(w, r, err)
		return
	}
	hall := allSeats(show.Layout)
	for _, seat := range req.Seats {
		if !slices.Contains(hall, seat) {
			writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "seat "+seat+" does not exist in this hall")
			return
		}
	}
	seats := slices.Clone(req.Seats)
	sortSeats(seats) // hall order everywhere: hold, booking and event
	now := a.Now()
	if !show.StartsAt.After(now) {
		writeError(w, http.StatusBadRequest, "VALIDATION_ERROR", "the show has already started")
		return
	}

	// Two checks, because they guard different things: booking_seats catches
	// seats that are already booked (Redis knows nothing about them), and
	// SET NX in Holds.Create stops two holds racing for the same free seat.
	// A booking can still commit after this read, so UNIQUE(show_id, seat_id)
	// at booking time stays the final guard against double booking.
	booked, err := a.Bookings.BookedSeats(r.Context(), show.ID)
	if err != nil {
		a.internalError(w, r, "read booked seats", err)
		return
	}
	var alreadyBooked []string
	for _, seat := range seats {
		if slices.Contains(booked, seat) {
			alreadyBooked = append(alreadyBooked, seat)
		}
	}
	if len(alreadyBooked) > 0 { // nothing has been written to Redis yet
		a.metrics.holds.WithLabelValues("seat_taken").Inc()
		writeError(w, http.StatusConflict, "SEAT_TAKEN", "seats already booked: "+strings.Join(alreadyBooked, ", "))
		return
	}

	hold := holds.Hold{ID: newUUID(), UserID: user.Subject, ShowID: show.ID, Seats: seats}
	err = a.Holds.Create(r.Context(), hold)
	if errors.Is(err, holds.ErrSeatTaken) {
		a.metrics.holds.WithLabelValues("seat_taken").Inc()
		writeError(w, http.StatusConflict, "SEAT_TAKEN", "one or more seats are already taken")
		return
	}
	if err != nil {
		a.internalError(w, r, "create hold", err)
		return
	}
	a.metrics.holds.WithLabelValues("created").Inc()
	writeJSON(w, http.StatusCreated, map[string]string{
		"holdId":    hold.ID,
		"expiresAt": now.Add(holds.TTL).UTC().Format(time.RFC3339),
	})
}

// deleteHold handles DELETE /api/booking/holds/{holdId}: only the owner may
// release a hold; anyone else gets 404, as if it did not exist.
func (a *api) deleteHold(w http.ResponseWriter, r *http.Request) {
	user, ok := a.caller(w, r)
	if !ok {
		return
	}
	hold, err := a.Holds.Get(r.Context(), r.PathValue("holdId"))
	if errors.Is(err, holds.ErrNotFound) || (err == nil && hold.UserID != user.Subject) {
		writeError(w, http.StatusNotFound, "NOT_FOUND", "hold not found")
		return
	}
	if err != nil {
		a.internalError(w, r, "read hold", err)
		return
	}
	if err := a.Holds.Release(r.Context(), hold); err != nil {
		a.internalError(w, r, "release hold", err)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

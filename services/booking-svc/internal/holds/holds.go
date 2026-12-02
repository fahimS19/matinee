// Package holds keeps temporary seat holds in Redis (ARCHITECTURE.md §2.5, ADR-007).
//
//	seat:{showId}:{seatId} = holdId                      TTL 300 s, set with SET NX EX
//	hold:{holdId}          = {"userId","showId","seats"} TTL 300 s
package holds

import (
	"context"
	"encoding/json"
	"errors"
	"time"

	"github.com/redis/go-redis/v9"
)

// TTL is how long a hold lasts.
const TTL = 300 * time.Second

var (
	// ErrSeatTaken means another hold already has one of the seats.
	ErrSeatTaken = errors.New("seat already held")
	// ErrNotFound means the hold does not exist (never did, released or expired).
	ErrNotFound = errors.New("hold not found")
)

// Hold is the value stored under hold:{holdId}.
type Hold struct {
	ID     string   `json:"-"`
	UserID string   `json:"userId"`
	ShowID string   `json:"showId"`
	Seats  []string `json:"seats"`
}

// releaseScript deletes a seat key only if it still holds this hold's id.
// GET and DEL run as one atomic step inside Redis, so an expired hold can
// never delete a key that another hold has taken in the meantime.
var releaseScript = redis.NewScript(`
if redis.call("GET", KEYS[1]) == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0`)

// Redis stores holds in Redis.
type Redis struct {
	client *redis.Client
}

// New wraps a Redis client.
func New(client *redis.Client) *Redis {
	return &Redis{client: client}
}

func seatKey(showID, seatID string) string { return "seat:" + showID + ":" + seatID }
func holdKey(holdID string) string         { return "hold:" + holdID }

// Ping checks that Redis answers (used by /readyz).
func (r *Redis) Ping(ctx context.Context) error {
	return r.client.Ping(ctx).Err()
}

// Create takes every seat of h for TTL, all or nothing. If any seat is
// already held, the seats taken by this call are released and ErrSeatTaken
// is returned. On success it also stores the hold itself.
func (r *Redis) Create(ctx context.Context, h Hold) error {
	var taken []string
	for _, seat := range h.Seats {
		ok, err := r.client.SetNX(ctx, seatKey(h.ShowID, seat), h.ID, TTL).Result()
		if err != nil || !ok {
			r.releaseSeats(ctx, h.ID, h.ShowID, taken)
			if err != nil {
				return err
			}
			return ErrSeatTaken
		}
		taken = append(taken, seat)
	}

	value, err := json.Marshal(h)
	if err != nil {
		r.releaseSeats(ctx, h.ID, h.ShowID, taken)
		return err
	}
	if err := r.client.Set(ctx, holdKey(h.ID), value, TTL).Err(); err != nil {
		r.releaseSeats(ctx, h.ID, h.ShowID, taken)
		return err
	}
	return nil
}

// Get returns the hold, or ErrNotFound if it is gone (expired or released).
func (r *Redis) Get(ctx context.Context, holdID string) (Hold, error) {
	value, err := r.client.Get(ctx, holdKey(holdID)).Bytes()
	if errors.Is(err, redis.Nil) {
		return Hold{}, ErrNotFound
	}
	if err != nil {
		return Hold{}, err
	}
	var h Hold
	if err := json.Unmarshal(value, &h); err != nil {
		return Hold{}, err
	}
	h.ID = holdID
	return h, nil
}

// Release frees the hold's seats (only those still held by it) and deletes the hold.
func (r *Redis) Release(ctx context.Context, h Hold) error {
	if err := r.releaseSeats(ctx, h.ID, h.ShowID, h.Seats); err != nil {
		return err
	}
	return r.client.Del(ctx, holdKey(h.ID)).Err()
}

// releaseSeats runs the compare-and-delete script for each seat and returns
// the first error (it still tries every seat).
func (r *Redis) releaseSeats(ctx context.Context, holdID, showID string, seats []string) error {
	var firstErr error
	for _, seat := range seats {
		err := releaseScript.Run(ctx, r.client, []string{seatKey(showID, seat)}, holdID).Err()
		if err != nil && firstErr == nil {
			firstErr = err
		}
	}
	return firstErr
}

// Holders returns, for each seat, the id of the hold that has it ("" if free),
// read with one MGET. The result has the same order as seats.
func (r *Redis) Holders(ctx context.Context, showID string, seats []string) ([]string, error) {
	if len(seats) == 0 {
		return nil, nil
	}
	keys := make([]string, len(seats))
	for i, seat := range seats {
		keys[i] = seatKey(showID, seat)
	}
	values, err := r.client.MGet(ctx, keys...).Result()
	if err != nil {
		return nil, err
	}
	holders := make([]string, len(values))
	for i, v := range values {
		if s, ok := v.(string); ok { // missing keys come back as nil
			holders[i] = s
		}
	}
	return holders, nil
}

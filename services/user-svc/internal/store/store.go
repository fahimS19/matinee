// Package store keeps users in PostgreSQL (database "users", ARCHITECTURE.md §2.5).
package store

import (
	"context"
	_ "embed"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
)

//go:embed schema.sql
var schema string

// uniqueViolation is PostgreSQL's error code for a broken UNIQUE constraint.
const uniqueViolation = "23505"

var (
	// ErrEmailTaken means another user already has this email.
	ErrEmailTaken = errors.New("email already registered")
	// ErrNotFound means no user matched.
	ErrNotFound = errors.New("user not found")
)

// User is one row of the users table.
type User struct {
	ID           string
	Email        string
	Name         string
	PasswordHash string
	CreatedAt    time.Time
}

// Postgres stores users through a connection pool.
type Postgres struct {
	pool *pgxpool.Pool
}

// New wraps an open pool.
func New(pool *pgxpool.Pool) *Postgres {
	return &Postgres{pool: pool}
}

// EnsureSchema creates the table if it does not exist yet.
func (p *Postgres) EnsureSchema(ctx context.Context) error {
	_, err := p.pool.Exec(ctx, schema)
	return err
}

// Ping checks that the database answers (used by /readyz).
func (p *Postgres) Ping(ctx context.Context) error {
	return p.pool.Ping(ctx)
}

// CreateUser inserts a user and returns it with its generated id and created_at.
func (p *Postgres) CreateUser(ctx context.Context, email, name, passwordHash string) (User, error) {
	u := User{Email: email, Name: name, PasswordHash: passwordHash}
	err := p.pool.QueryRow(ctx,
		`INSERT INTO users (email, name, password_hash) VALUES ($1, $2, $3)
		 RETURNING id::text, created_at`,
		email, name, passwordHash,
	).Scan(&u.ID, &u.CreatedAt)

	var pgErr *pgconn.PgError
	if errors.As(err, &pgErr) && pgErr.Code == uniqueViolation {
		return User{}, ErrEmailTaken
	}
	if err != nil {
		return User{}, err
	}
	return u, nil
}

// UserByEmail returns the user with this (already lowercased) email.
func (p *Postgres) UserByEmail(ctx context.Context, email string) (User, error) {
	return p.getUser(ctx, `WHERE email = $1`, email)
}

// UserByID returns the user with this id.
func (p *Postgres) UserByID(ctx context.Context, id string) (User, error) {
	// id comes from the "sub" of a token this service signed, so it is always a valid UUID.
	return p.getUser(ctx, `WHERE id = $1`, id)
}

func (p *Postgres) getUser(ctx context.Context, where string, arg string) (User, error) {
	var u User
	err := p.pool.QueryRow(ctx,
		`SELECT id::text, email, name, password_hash, created_at FROM users `+where, arg,
	).Scan(&u.ID, &u.Email, &u.Name, &u.PasswordHash, &u.CreatedAt)
	if errors.Is(err, pgx.ErrNoRows) {
		return User{}, ErrNotFound
	}
	if err != nil {
		return User{}, err
	}
	return u, nil
}

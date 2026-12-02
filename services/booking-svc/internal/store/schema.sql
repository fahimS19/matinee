-- bookings database (ARCHITECTURE.md §2.5). Run by the service at every startup,
-- so it must stay idempotent; later changes additive only. The database and
-- the booking_svc login are created by the platform, never by the service (ADR-035).

CREATE TABLE IF NOT EXISTS bookings (
    id             uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id        uuid        NOT NULL,
    show_id        text        NOT NULL,
    movie_id       text        NOT NULL,
    movie_title    text        NOT NULL,
    show_starts_at timestamptz NOT NULL,
    seat_count     integer     NOT NULL CHECK (seat_count > 0),
    amount_cents   bigint      NOT NULL CHECK (amount_cents > 0),
    currency       text        NOT NULL,
    status         text        NOT NULL CHECK (status IN ('PENDING', 'CONFIRMED', 'FAILED')),
    payment_id     text,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now()
);

-- "My bookings, newest first" and the daily export (by updated_at).
CREATE INDEX IF NOT EXISTS bookings_user_created_idx ON bookings (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS bookings_updated_idx ON bookings (updated_at);

-- One row per booked seat. UNIQUE(show_id, seat_id) is the final guard
-- against double booking (ADR-007). Rows of a FAILED booking are deleted.
CREATE TABLE IF NOT EXISTS booking_seats (
    booking_id uuid NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    show_id    text NOT NULL,
    seat_id    text NOT NULL,
    UNIQUE (show_id, seat_id)
);
CREATE INDEX IF NOT EXISTS booking_seats_booking_idx ON booking_seats (booking_id);

-- Transactional outbox (ADR-038): events written in the same transaction as
-- the booking change, published to RabbitMQ later by the relay loop.
-- id is the event's eventId.
CREATE TABLE IF NOT EXISTS outbox (
    id           uuid        PRIMARY KEY,
    routing_key  text        NOT NULL,
    payload      json        NOT NULL, -- json, not jsonb: keeps the exact text that is published
    created_at   timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);
-- Small index over only the rows the relay still has to send.
CREATE INDEX IF NOT EXISTS outbox_unpublished_idx ON outbox (created_at) WHERE published_at IS NULL;

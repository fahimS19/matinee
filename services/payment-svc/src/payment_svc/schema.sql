-- payments table (ARCHITECTURE.md §2.5). Run by the service at every startup, so it
-- must stay idempotent. The database and the payment_svc login are created by the
-- platform, never by the service (ADR-035).
-- Only the last 4 card digits are stored; the full number never reaches the database.
CREATE TABLE IF NOT EXISTS payments (
    id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    idempotency_key text        NOT NULL UNIQUE,
    booking_id      text        NOT NULL,
    user_id         text        NOT NULL,
    amount_cents    bigint      NOT NULL CHECK (amount_cents > 0),
    currency        text        NOT NULL,
    card_last4      char(4)     NOT NULL,
    status          text        NOT NULL CHECK (status IN ('APPROVED', 'DECLINED')),
    created_at      timestamptz NOT NULL DEFAULT now()
);

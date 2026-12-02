-- users table (ARCHITECTURE.md §2.5). Run by the service at every startup, so it
-- must stay idempotent. The database and the user_svc login are created by the
-- platform, never by the service (ADR-035).
CREATE TABLE IF NOT EXISTS users (
    id            uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    email         text        NOT NULL UNIQUE,
    name          text        NOT NULL,
    password_hash text        NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);

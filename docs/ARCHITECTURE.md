# Matinee — Architecture

Matinee is a cinema booking product made production-ready for the BJIT Academy YSD Batch 6 DevOps final project (1–29 Dec 2026). The application is deliberately small; the platform around it is the deliverable.

Trainee ID: `30246` (name prefix `trainee-30246-matinee-`). AWS region: `us-east-1` (ADR-032).

---

## 1. Constraints that shape the design

| Source            | Constraint                                                                                                                                                                                                                                                                                          |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Handbook §3.1     | ≥ 4 services with one business job each, a customer UI, data owned per service, ≥ 2 kinds of data store, direct service calls, ≥ 1 background job, > 1 language                                                                                                                                     |
| Handbook §4       | 10 must-haves: DEV + PROD, all as code, Kubernetes, safe automated releases, observability + SLO, backup/restore + failure tests, security, daily data report, cost control, handover docs                                                                                                          |
| AWS guideline     | One region; one `t3a.medium` (2 vCPU, 4 GiB), gp3 ≤ 30 GB; no NAT gateway, Elastic IP or load balancer; allowed services: EC2, VPC, EBS, S3, ECR, IAM (own roles + boundary), SSM, CloudWatch, SNS, Lambda, EventBridge, Cost Explorer; 5 mandatory tags; name prefix; server stopped every evening |
| Data guideline    | Export → S3 raw → Databricks Free Edition volume (push) → bronze/silver/gold → AI/BI dashboard → email on failure; MERGE, backfill, rebuild from raw; everything as code (Asset Bundles)                                                                                                            |
| Redmine guideline | Every commit references a ticket (`refs #<ticket>`)                                                                                                                                                                                                                                                 |
| Handbook §1.3     | No paid third-party services, domains or certificates                                                                                                                                                                                                                                               |

---

## 2. Application

### 2.1 Services

| Service            | Business job                                       | Language / framework                                    | Data store                       | Exposed via gateway    |
| ------------------ | -------------------------------------------------- | ------------------------------------------------------- | -------------------------------- | ---------------------- |
| `frontend`         | Customer UI: browse, pick seats, pay, see bookings | React + Vite, served by `nginx-unprivileged`            | —                                | `/`                    |
| `user-svc`         | Register, login, issue JWT                         | Go (`net/http`, `pgx`, `golang-jwt`)                    | PostgreSQL db `users`            | `/api/users`           |
| `catalog-svc`      | Movies, halls, shows (times, price, seat layout)   | Node.js 24 LTS + TypeScript (Fastify, `mongodb` driver) | MongoDB db `catalog`             | `/api/catalog`         |
| `booking-svc`      | Seat map, seat holds, bookings                     | Go (`net/http`, `pgx`, `go-redis`, `amqp091-go`)        | PostgreSQL db `bookings` + Redis | `/api/booking`         |
| `payment-svc`      | Mock payment (approve / decline), idempotent       | Python 3.14 (FastAPI, `psycopg` 3 + `psycopg_pool`)     | PostgreSQL db `payments`         | **No** — internal only |
| `notification-svc` | Background: send e-ticket on `booking.confirmed`   | Python 3.14 (`pika`)                                    | — (stateless)                    | **No** — consumer only |

Supporting code (not business services):

| Component              | Purpose                                                                               | Language     |
| ---------------------- | ------------------------------------------------------------------------------------- | ------------ |
| `tools/data-generator` | Creates realistic daily activity through the public API (register, browse, hold, pay / decline / abandon); runs once and exits | Python 3.14, standard library only |
| `data/export`          | Daily incremental export → S3 raw → Databricks volume → trigger Databricks job        | Python       |
| `data/databricks`      | Databricks Asset Bundle: jobs, bronze/silver/gold tables, data checks, dashboard      | Python / SQL |

Features are intentionally minimal. No admin UI: catalog data is loaded by a seed script.

### 2.2 Conventions every service follows

| Concern    | Convention                                                                                                                                                                                                                                                                       |
| ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Port       | Container listens on `8080` (frontend too)                                                                                                                                                                                                                                       |
| Health     | `GET /healthz` = process alive (liveness). `GET /readyz` = dependencies reachable (readiness)                                                                                                                                                                                    |
| Metrics    | `GET /metrics` in Prometheus format: request count, latency histogram, errors by route and status                                                                                                                                                                                |
| Logs       | JSON lines to stdout: `ts`, `level`, `service`, `request_id`, `msg`, plus context fields. No secrets or card numbers in logs                                                                                                                                                     |
| Request ID | Read `X-Request-ID` or generate one; propagate on outgoing calls; return in response                                                                                                                                                                                             |
| Config     | Environment variables only (`UPPER_SNAKE_CASE`). Secrets come from Kubernetes Secrets (env or mounted file), never from code or image                                                                                                                                            |
| Shutdown   | Handle `SIGTERM`: stop accepting, finish in-flight requests (≤ 20 s), close connections                                                                                                                                                                                          |
| Timeouts   | Outgoing HTTP: 2 s timeout, 1 retry with backoff, only for idempotent or idempotency-keyed calls                                                                                                                                                                                 |
| Errors     | JSON `{ "error": { "code": "SEAT_TAKEN", "message": "..." } }` with correct HTTP status                                                                                                                                                                                          |
| Tests      | Unit tests for core logic in every service (Go `testing`, Vitest, pytest)                                                                                                                                                                                                        |
| Image      | Multi-stage build, non-root user, read-only root filesystem, pinned base image tag (never `latest`). Go → `golang:1.27.5-alpine3.24` build, `gcr.io/distroless/static:nonroot` pinned by digest (uid 65532); Node → `node:24.23.0-alpine3.24` (user `node`; runtime stage `apk upgrade`, no npm/npx/corepack); Python → `python:3.14.11-slim-trixie` (uid 10001, venv in `/opt/venv`, deps from `constraints.txt`, ADR-042; no pip in the runtime image); frontend → `nginxinc/nginx-unprivileged:1.31.7-alpine3.24` (uid 101, tmpfs `/tmp` only; `apk upgrade` at build). Every image must pass Trivy with no fixable HIGH/CRITICAL finding (ADR-066). Every image has a `HEALTHCHECK` on `/readyz` (frontend `/healthz`); the Go binaries check themselves with `<binary> healthcheck` because distroless has no shell or curl (ADR-043). Kubernetes uses its own HTTP probes |
| API prefix | Each service serves its full public prefix (e.g. booking-svc serves `/api/booking/...`); the gateway does no path rewriting                                                                                                                                                      |
| Schema     | Services that own a PostgreSQL database embed one idempotent `schema.sql` (`CREATE TABLE IF NOT EXISTS …`, later changes additive only) and run it at startup, retrying every 2 s for up to 30 s, then exit. The platform creates the database and login; the service never does (ADR-035). catalog-svc (MongoDB) follows the same rule for its indexes (`createIndexes`, idempotent) |

Common environment variables:

| Variable                 | Used by                | Meaning                                                  |
| ------------------------ | ---------------------- | -------------------------------------------------------- |
| `PORT`                   | all                    | Listen port (default `8080`)                             |
| `LOG_LEVEL`              | all                    | `debug` / `info` / `warn` / `error`                      |
| `JWT_PUBLIC_KEY_FILE`    | user, booking          | Path to user-svc public key (PEM)                        |
| `JWT_PRIVATE_KEY_FILE`   | user                   | Path to signing key (PEM)                                |
| `DATABASE_URL`           | user, booking, payment | PostgreSQL DSN for that service's own database and login |
| `MONGODB_URI`            | catalog                | MongoDB connection string                                |
| `REDIS_URL`              | booking                | Redis connection string                                  |
| `RABBITMQ_URL`           | booking, notification  | AMQP URL                                                 |
| `CATALOG_URL`            | booking                | `http://catalog-svc:8080`                                |
| `PAYMENT_URL`            | booking                | `http://payment-svc:8080`                                |
| `SMTP_HOST`, `SMTP_PORT` | notification           | Mailpit in DEV (port default `1025`); `SMTP_HOST` unset in PROD → log delivery |
| `NOTIFY_FROM`            | notification           | `From` address of the e-ticket (default `tickets@matinee.local`) |

### 2.3 Authentication

- user-svc signs JWTs with **RS256** (private key in a Secret, only mounted into user-svc).
- Every service with protected routes (booking-svc) gets the **public key** and **verifies the signature** locally. No call to user-svc per request. catalog-svc has only public routes and no key (ADR-037).
- Claims: `sub` (user UUID), `email`, `iat`, `exp` (60 min). `iss` = `matinee-user-svc`.
- Passwords stored as bcrypt hashes.
- Public routes: list movies and shows, seat map, register, login. Everything under holds and bookings requires a valid token.

### 2.4 API surface (v1)

user-svc

| Method | Path                  | Notes                                                                                                                                                  |
| ------ | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| POST   | `/api/users/register` | `{email, password, name}` → `201 {id, email}`; email trimmed + lowercased; password 8–72 bytes; `400 VALIDATION_ERROR`, `409 EMAIL_TAKEN`             |
| POST   | `/api/users/login`    | `{email, password}` → `200 {token, expiresAt}` (RFC 3339 UTC); `401 INVALID_CREDENTIALS` for unknown email and wrong password alike                  |
| GET    | `/api/users/me`       | Requires JWT → `200 {id, email, name, createdAt}`; `401 UNAUTHORIZED`                                                                                  |

catalog-svc

| Method | Path                                                  | Notes                                                                                                                               |
| ------ | ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/api/catalog/movies`                                 | `200 [{id, title, genre[], durationMin, rating, posterUrl}]` sorted by id                                                           |
| GET    | `/api/catalog/movies/{movieId}`                       | `200` the list fields + `synopsis`; `404 NOT_FOUND`                                                                                 |
| GET    | `/api/catalog/movies/{movieId}/shows?date=YYYY-MM-DD` | `200 [show]` of a movie on a day (`[]` if none); `400 VALIDATION_ERROR`; `404 NOT_FOUND` for an unknown movie                      |
| GET    | `/api/catalog/shows/{showId}`                         | `200` show: id, movieId, movieTitle, hallId, startsAt, priceCents, currency, layout `{rows, seatsPerRow}`, capacity; `404 NOT_FOUND`. Also used by booking-svc |
| GET    | `/api/catalog/shows?date=YYYY-MM-DD`                  | `200 [show]`, all shows of a day (used by the data export for capacity); `400 VALIDATION_ERROR`                                    |

catalog-svc rules: all routes public (no JWT). Lists are bare JSON arrays; ids are the stable seed ids (`mv-001`, `hall-1`, `sh-2026-12-03-h1-1830`), returned as `id`. `date` is required, a real calendar day `YYYY-MM-DD` meaning a day in **Asia/Dhaka** (UTC+06:00): `2026-12-03` = `[2026-12-02T18:00Z, 2026-12-03T18:00Z)`. `startsAt` is ISO 8601 UTC; show lists are sorted by `startsAt`. `capacity` = `rows × seatsPerRow`.

booking-svc

| Method | Path                                | Notes                                                                               |
| ------ | ----------------------------------- | ----------------------------------------------------------------------------------- |
| GET    | `/api/booking/shows/{showId}/seats` | Public. `200 {showId, layout:{rows, seatsPerRow}, seats:[{id, state}]}`, state `AVAILABLE` / `HELD` / `BOOKED`; `404 NOT_FOUND`; `503 DEPENDENCY_UNAVAILABLE` (catalog, PostgreSQL or Redis down) |
| POST   | `/api/booking/holds`                | JWT. `{showId, seats:["C5","C6"]}` → `201 {holdId, expiresAt}` (RFC 3339 UTC); `400 VALIDATION_ERROR` (1–6 seats, no duplicates, seats in the hall, show not started); `404 NOT_FOUND` (unknown show); `409 SEAT_TAKEN` (a seat is already held or booked) |
| DELETE | `/api/booking/holds/{holdId}`       | JWT. Release own hold → `204`; unknown, expired or someone else's → `404 NOT_FOUND` |
| POST   | `/api/booking/bookings`             | JWT. `{holdId, cardNumber}` (13–19 digits) → `201` booking (`CONFIRMED`); `400 VALIDATION_ERROR`; `402 PAYMENT_DECLINED`; `404 NOT_FOUND` (someone else's hold); `409 HOLD_EXPIRED` / `409 SEAT_TAKEN`; `503 DEPENDENCY_UNAVAILABLE` (catalog or payment unreachable) |
| GET    | `/api/booking/bookings`             | JWT. `200 [booking]`, the caller's bookings, newest first                           |
| GET    | `/api/booking/bookings/{bookingId}` | JWT. `200` booking; someone else's or unknown → `404 NOT_FOUND`                     |

Frontend use of this API (details in services/frontend/README.md): relative `/api/...` paths only (same origin through the Gateway; the Vite dev proxy locally), a new `X-Request-ID` on every call, shown to the user as "quote this id" in every error message. Error handling: `SEAT_TAKEN` → reload the seat map; `HOLD_EXPIRED` → back to the seats; `PAYMENT_DECLINED` → stay on checkout and hold the same seats again (booking-svc released the hold); `401` on a call with a token → drop the token, log in, return; `DEPENDENCY_UNAVAILABLE` / 5xx / no answer → "try again". The token is kept in `sessionStorage` (ADR-041).

Booking JSON: `{id, userId, showId, movieId, movieTitle, showStartsAt, seats, seatCount, amountCents, currency, status, paymentId, createdAt, updatedAt}`. Times are RFC 3339 UTC. `paymentId` is `null` until payment-svc answers. A `FAILED` booking has `seats: []` (its seat rows are deleted, §2.6), while `seatCount` keeps the count. Seat ids are in hall order (`A2` before `A10`). Missing or invalid token → `401 UNAUTHORIZED`. The card number is passed only to payment-svc: booking-svc never stores, logs or returns it.

payment-svc (cluster-internal, reachable only from booking-svc)

| Method | Path                    | Notes                                                                                                                                                                                                  |
| ------ | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| POST   | `/payments`             | `{idempotencyKey, bookingId, userId, amountCents, currency, cardNumber}` → `201 {paymentId, status: APPROVED/DECLINED}` for a new key; `200` same body for a repeat; `409 IDEMPOTENCY_CONFLICT`; `400 VALIDATION_ERROR` |
| GET    | `/payments/{paymentId}` | `200 {paymentId, bookingId, userId, amountCents, currency, cardLast4, status, createdAt}` (RFC 3339 UTC); `404 NOT_FOUND`                                                                             |

Mock rule: every card is approved except test card `4000000000000002` (declined). A decline is a normal `201`, not an error. Only the last 4 digits are stored; the full number is never stored, returned or logged.

- Validation: ids (`idempotencyKey`, `bookingId`, `userId`) 1–100 characters after trimming; `amountCents` integer > 0; `currency` = `BDT`; `cardNumber` a string of 13–19 digits.
- Idempotency: `INSERT … ON CONFLICT (idempotency_key) DO NOTHING RETURNING`, then read the existing row, so simultaneous requests with one key create one row. A repeat is "the same body" when `bookingId`, `userId`, `amountCents`, `currency` and the card's last 4 digits match (the full number is not stored, so it cannot be compared).
- No JWT: the service is internal; NetworkPolicy limits callers to booking-svc.

### 2.5 Data model

**PostgreSQL** — one server, three databases, one login each. A login can only connect to its own database.

| Database   | Login         | Tables                                                                                                                                                                                                                                      |
| ---------- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `users`    | `user_svc`    | `users(id uuid pk, email unique, name, password_hash, created_at, updated_at)`                                                                                                                                                              |
| `bookings` | `booking_svc` | `bookings(id uuid pk, user_id, show_id, movie_id, movie_title, show_starts_at, seat_count, amount_cents, currency, status, payment_id, created_at, updated_at)`; `booking_seats(booking_id fk ON DELETE CASCADE, show_id, seat_id, UNIQUE(show_id, seat_id))`; `outbox(id uuid pk = eventId, routing_key, payload json, created_at, published_at null)` (ADR-038) |
| `payments` | `payment_svc` | `payments(id uuid pk, idempotency_key UNIQUE, booking_id, user_id, amount_cents, currency, card_last4, status, created_at)`                                                                                                                 |

- Extra login `etl_reader`: read-only on `bookings` (used by the data export).
- Databases and logins are created once, on an empty data directory, by `deploy/platform/postgres/init-databases.sh` (passwords from env; the same file in compose and in the Kubernetes StatefulSet). Each login owns its database; `CONNECT` is revoked from `PUBLIC`; `etl_reader` gets `SELECT` through default privileges on the tables booking_svc creates later.
- Money is stored as integer minor units (`amount_cents`), currency `BDT`.
- `bookings.updated_at` is maintained on every status change (incremental export key).
- `movie_title` and `show_starts_at` are copied into the booking at creation (reports never need a cross-service join).
- `bookings` indexes: `(user_id, created_at DESC)` (my bookings) and `(updated_at)` (export). `outbox` has a partial index on `created_at WHERE published_at IS NULL`. `payload` is `json`, not `jsonb`, so the exact published text is kept.

**MongoDB** — database `catalog`

| Collection | Document                                                          |
| ---------- | ----------------------------------------------------------------- |
| `movies`   | `{_id, title, genre[], durationMin, rating, posterUrl, synopsis}` |
| `halls`    | `{_id, name, rows, seatsPerRow}` — capacity = rows × seatsPerRow  |
| `shows`    | `{_id, movieId, hallId, startsAt, priceCents, currency}`          |

Login `catalog_svc` with `readWrite` on `catalog` only, created by `deploy/platform/mongo/init-catalog-user.js`; the root login is used only by that init (ADR-043). `_id` values are stable strings from the seed (ADR-036); `startsAt` is a BSON date (UTC). Indexes: `shows {startsAt: 1}`, `shows {movieId: 1, startsAt: 1}`, created by catalog-svc at startup. Seat IDs: row letter + number, e.g. `A1` … `H10`.

**Redis** — seat holds only (nothing durable)

| Key                      | Value                            | TTL                             |
| ------------------------ | -------------------------------- | ------------------------------- |
| `seat:{showId}:{seatId}` | `holdId`                         | 300 s, set with `SET NX EX 300` |
| `hold:{holdId}`          | JSON `{userId, showId, seats[]}` | 300 s                           |

A seat key is deleted only if it still holds the releasing `holdId` (Lua compare-and-delete), so an expired hold can never free a seat someone else holds now. The seat map reads all of a show's seat keys with one `MGET`.

**RabbitMQ**

| Object                       | Name                                                 |
| ---------------------------- | ---------------------------------------------------- |
| Exchange (topic, durable)    | `matinee.events`                                     |
| Routing key                  | `booking.confirmed`                                  |
| Queue (quorum, durable)      | `notification.booking-confirmed`, args `x-dead-letter-exchange: matinee.dlx`, `x-delivery-limit: 5` |
| Dead-letter exchange / queue | `matinee.dlx` (durable topic) / `notification.booking-confirmed.dlq` (durable, bound with `booking.confirmed`) |

Event `booking.confirmed` (JSON, persistent message, publisher confirms):

```json
{
  "eventId": "uuid",
  "eventType": "booking.confirmed",
  "occurredAt": "2026-12-10T12:00:00Z",
  "bookingId": "uuid",
  "userId": "uuid",
  "email": "user@example.com",
  "movieTitle": "string",
  "showStartsAt": "2026-12-10T18:00:00+06:00",
  "seats": ["C5", "C6"],
  "amountCents": 80000,
  "currency": "BDT"
}
```

Consumer side (notification-svc, ADR-040): it declares both exchanges, both queues and the bindings at every (re)connect. Prefetch 1, manual ack. Valid event → e-ticket sent → `ack`. Already handled `eventId` → `ack` without sending (in-memory set of the last 10 000 ids; a restart can cause one duplicate email, which at-least-once allows). Invalid JSON or a missing/wrong field → `reject` without requeue → DLQ at once. Send failure → wait 2 s, `reject` with requeue (not `nack`: since RabbitMQ 4.3 only `reject` counts towards the delivery limit) → after 6 attempts RabbitMQ dead-letters it (`x-death` reason `delivery_limit`). The email address is logged masked only (`f***@gmail.com`).

Topology at broker start (ADR-043): `deploy/platform/rabbitmq/definitions.json` holds both exchanges, both queues (same arguments as notification-svc) and both bindings, but no users. A one-shot import (`import-definitions.sh`, a POST to the management API `/api/definitions`) runs once the broker is healthy and before booking-svc and notification-svc start, so no event can be dropped for lack of a queue. It is not loaded with `load_definitions`, because then RabbitMQ 4.4 skips creating the default user, and the login must come from a Secret. `deploy/platform/rabbitmq/rabbitmq.conf` sets `vm_memory_high_watermark.absolute = 200MiB`.

Publisher side (booking-svc, ADR-038): the event is written to `outbox` in the same transaction that confirms the booking. A background relay sends unpublished rows every second (persistent, `message-id` = `eventId`, `content-type: application/json`) and sets `published_at` only after the publisher confirm, so delivery is at-least-once. Each round runs in one transaction that takes its rows with `FOR UPDATE SKIP LOCKED`, so with two booking-svc pods each row is sent by one relay (ADR-073). booking-svc declares only the exchange, when it starts; the queue, its binding and the DLX belong to notification-svc. `showStartsAt` is Asia/Dhaka (`+06:00`); `occurredAt` is UTC.

### 2.6 Booking flow

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant F as frontend
    participant G as Traefik
    participant U as user-svc
    participant K as catalog-svc
    participant B as booking-svc
    participant R as Redis
    participant P as payment-svc
    participant Q as RabbitMQ
    participant N as notification-svc

    C->>G: GET /
    G->>F: static app
    F->>K: GET /api/catalog/movies (+ shows)
    F->>B: GET /api/booking/shows/{id}/seats
    B->>R: held seats
    F->>U: POST /api/users/login
    U-->>F: JWT
    F->>B: POST /api/booking/holds (JWT)
    B->>K: GET /api/catalog/shows/{id}
    B->>R: SET seat:{show}:{seat} NX EX 300 (each seat)
    B-->>F: holdId, expiresAt
    F->>B: POST /api/booking/bookings {holdId, card}
    B->>B: insert booking PENDING + booking_seats
    B->>P: POST /payments (idempotencyKey = bookingId)
    P-->>B: APPROVED
    B->>B: status CONFIRMED + outbox row (one transaction)
    B->>R: delete hold keys
    B-->>F: 201 CONFIRMED
    B->>Q: outbox relay publishes booking.confirmed (confirm, then published_at)
    Q->>N: deliver
    N->>N: send e-ticket (Mailpit / log), ack
```

Rules:

- Seat state = all seats of the hall − rows in `booking_seats` − keys in Redis.
- Hold: first, if any requested seat has a `booking_seats` row, return `409 SEAT_TAKEN` naming those seats, with nothing written to Redis. Then, if any `SET NX` fails, release the seats already taken in this request and return `409 SEAT_TAKEN`. A booking can still commit after the check, so `UNIQUE(show_id, seat_id)` at booking time stays the final guard.
- Booking: `UNIQUE(show_id, seat_id)` is the final guard against double booking.
- Payment declined → booking `FAILED`, its `booking_seats` rows deleted, hold released, `402`.
- Payment call timeout → retry once with the same idempotency key; payment-svc returns the stored result for a known key.
- Payment still unreachable after the retry → booking `FAILED`, `booking_seats` rows deleted, hold released, `503 DEPENDENCY_UNAVAILABLE`. Known limitation: the payment may have succeeded (stored in payment-svc under the booking id); no automatic reconciliation.
- Hold missing at booking time, or any of its seat keys no longer carries its id → `409 HOLD_EXPIRED`; someone else's hold → `404`.
- Approved → `CONFIRMED` + `payment_id` + outbox event in one transaction, then the hold is released. Steps after the payment call finish even if the client disconnects.
- Seat map: catalog-svc, PostgreSQL or Redis not answering → `503 DEPENDENCY_UNAVAILABLE` (the client tries again), not `500`.
- `booking.confirmed` goes out through the transactional outbox (ADR-038); the relays of the two pods lock the rows they send, so each event is sent once in normal operation (ADR-073). RabbitMQ being down does not stop bookings, and booking-svc's `/readyz` checks only PostgreSQL and Redis.
- Booking statuses: `PENDING` → `CONFIRMED` | `FAILED`.
- Abandoned hold → Redis expires it after 5 min; no cleanup job.

---

## 3. Environments

|                | DEV                                                                                                                                                                          | PROD                                                                                                                                                                                              |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Host           | Vagrant VM on the laptop (VirtualBox provider), Ubuntu 24.04, 4 vCPU, 7 GiB RAM (ADR-046), private IP `192.168.56.10`                                                        | EC2 `t3a.medium`, Ubuntu 24.04, public subnet                                                                                                                                                     |
| Kubernetes     | k3s single node                                                                                                                                                              | k3s single node                                                                                                                                                                                   |
| Provisioning   | `Vagrantfile` + `infra/bootstrap/install-k3s.sh`                                                                                                                             | Terraform + user-data running the same `install-k3s.sh`                                                                                                                                           |
| GitOps         | Argo CD → `deploy/argocd/dev`                                                                                                                                                | Argo CD → `deploy/argocd/prod`                                                                                                                                                                    |
| CI             | Jenkins (Docker container on the VM, outside k3s)                                                                                                                            | — (no CI on the server)                                                                                                                                                                           |
| Images         | Pulled from ECR (pull token refreshed by a Jenkins job)                                                                                                                      | Pulled from ECR (instance role + k3s ECR credential provider)                                                                                                                                     |
| Object storage | none: the data export writes into its own pod (ADR-065)                                                                                                                      | S3                                                                                                                                                                                                |
| Secrets        | Sealed Secrets                                                                                                                                                               | AWS SSM Parameter Store + External Secrets Operator                                                                                                                                               |
| Email          | Mailpit                                                                                                                                                                      | Log output                                                                                                                                                                                        |
| Logs           | `kubectl logs` (no Fluent Bit, ADR-059)                                                                                                                                      | Fluent Bit → CloudWatch Logs `/trainee-30246/matinee/<container>`, 7-day retention, groups from `logs.tf` (ADR-059)                                                                               |
| Alerts         | Alertmanager → Mailpit                                                                                                                                                       | Alertmanager → SNS email                                                                                                                                                                          |
| URLs           | `http://matinee.local`, `argocd.matinee.local`, `prometheus.matinee.local`, `mailpit.matinee.local` (Windows hosts file → `192.168.56.10`); Jenkins `http://192.168.56.10:8081` | App: `https://<public-ip>/` (self-signed cert on the Gateway's HTTPS listener, HTTP → HTTPS redirect; ADR-027). Argo CD, Prometheus: **not public**, reached through SSM port forwarding. Grafana runs on the laptop (ADR-044) |
| Uptime         | When the laptop is on                                                                                                                                                        | 09:00–19:00 Asia/Dhaka, Mon–Fri (EventBridge Scheduler start/stop)                                                                                                                                |

k3s settings (both): bundled Traefik and ServiceLB kept (Traefik binds 80/443 on the node) with Traefik's Gateway API provider enabled, metrics-server kept (`kubectl top`), local-path storage (PROD path on the data volume), NetworkPolicy enforcement on (built in).

**`infra/bootstrap/install-k3s.sh`** (ADR-012) installs the cluster in both environments and can be run again safely. Pinned: k3s `v1.37.3+k3s1` (bundles Traefik 3.7.19) and the Gateway API `v1.6.3` standard-channel CRDs (k3s also ships a `gateway-api-crd` 1.7.1 chart, but in this release it fails and retries forever, so the script skips it with `gateway-api-crd.yaml.skip` before k3s starts and removes it from older clusters, ADR-055); both downloads are checked against a pinned SHA-256. It writes `/etc/rancher/k3s/config.yaml` and the Traefik `HelmChartConfig`, and waits until the node is Ready and GatewayClass `traefik` is Accepted.

| Variable       | Required  | DEV               | PROD                                       |
| -------------- | --------- | ----------------- | ------------------------------------------ |
| `MATINEE_ENV`  | yes       | `dev`             | `prod` (adds `matinee-tls` + HTTP → HTTPS) |
| `NODE_IP`      | yes       | `192.168.56.10`   | the instance's private IP                  |
| `STORAGE_PATH` | no        | — (k3s default)   | folder on the data volume (local-path)     |

**Gateway (ADR-034).** Traefik is the controller; routing is written with the Kubernetes Gateway API, not Ingress.

| Object                          | Where                                                   | Content                                                                                                                                                                                                 |
| ------------------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Traefik `HelmChartConfig`       | written by `install-k3s.sh` to the k3s manifests folder | Gateway API provider on; chart's default Gateway off; PROD: `web` → `websecure` redirect                                                                                                                |
| Gateway API CRDs (`v1.6.3`)     | installed by `install-k3s.sh`; k3s's own chart skipped (ADR-055) | standard channel: `GatewayClass`, `Gateway`, `HTTPRoute`, `GRPCRoute`, `ReferenceGrant`, `BackendTLSPolicy`, `ListenerSet`, `TCPRoute`, `TLSRoute`, `UDPRoute`                                         |
| `GatewayClass` `traefik`        | created by the Traefik chart                            | controller `traefik.io/gateway-controller`                                                                                                                                                              |
| `Gateway` `matinee-gateway`     | `deploy/platform/gateway/{base,dev,prod}`, namespace `platform` | DEV: listener `http` (port 8000). PROD: `http` (8000) + `https` (8443, TLS terminate, Secret `matinee-tls`). Routes allowed from namespaces labelled `matinee.io/gateway-access: "true"`                |
| `HTTPRoute` per exposed service | `deploy/apps/<service>/base/httproute.yaml`             | `/` → frontend, `/api/users` → user-svc, `/api/catalog` → catalog-svc, `/api/booking` → booking-svc; `PathPrefix`, no rewrite; backendRefs = stable + canary Service (weights managed by Argo Rollouts) |
| Admin `HTTPRoute`s (DEV only)   | next to the tool they expose: `deploy/platform/mailpit/`, `deploy/platform/argocd-route/`, `deploy/platform/monitoring/dev/` | hosts `argocd.matinee.local`, `prometheus.matinee.local`, `mailpit.matinee.local`                                                                                                                         |

Listener ports 8000/8443 are Traefik's entrypoint ports inside the pod; ServiceLB publishes them on the node as 80/443. `payment-svc` and `notification-svc` have no `HTTPRoute`.

### 3.1 Kubernetes layout

| Namespace       | Contents                                                                                                                 |
| --------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `matinee`       | frontend, user-svc, catalog-svc, booking-svc, payment-svc, notification-svc, data-generator CronJob, data-export CronJob |
| `data`          | PostgreSQL, MongoDB, Redis, RabbitMQ (own StatefulSets, official images, ADR-013/047), RabbitMQ definitions import Job, backup CronJobs |
| `monitoring`    | Prometheus, Alertmanager, node-exporter, kube-state-metrics, Fluent Bit (PROD). Grafana is not in the cluster (ADR-044)  |
| `argocd`        | Argo CD v3.6.4, chart 10.20.6 (no Dex, no notifications controller, no ApplicationSet controller); installed by `infra/bootstrap/install-argocd.sh` |
| `argo-rollouts` | Argo Rollouts controller v1.10.2 (`deploy/platform/argo-rollouts`: the project's release manifest, image by digest, requests/limits added) + Gateway API traffic-router plugin v0.18.0, copied from its image (pinned by digest) by an init container (ADR-061) |
| `platform`      | `matinee-gateway` Gateway (+ `matinee-tls` in PROD), External Secrets Operator (PROD)                                    |
| `kube-system`   | k3s defaults (Traefik as Gateway API controller, CoreDNS, metrics-server, local-path); Sealed Secrets controller 0.41.2 (DEV, chart 2.22.0, ADR-052) |

Workload rules: every container has CPU/memory requests and limits, liveness + readiness probes, `runAsNonRoot`, read-only root FS, dropped capabilities; Pod Security Standard `restricted` enforced (version `v1.37`) on `matinee` and `data`, so a pod that breaks it is refused (#661190, ADR-071). In PROD booking-svc and catalog-svc run 2 replicas with a PodDisruptionBudget (`minAvailable: 1`); no HPA: the single node has a fixed size, so more pods would not add capacity. Business services deploy as Argo Rollouts `Rollout` objects: canary 20 % → 50 % → 100 % with a Prometheus analysis after each step (ADR-061; frontend has no `/metrics`, so it waits 30 s instead). The four services behind the gateway have a stable and a canary `Service` (`<service>` and `<service>-canary`) and the Gateway API plugin sets the stable/canary weights in their `HTTPRoute`; payment-svc and notification-svc only consume queues, so their canary is by replica count with one `Service`.

Canary analysis (`deploy/platform/canary-analysis`, Application `canary-analysis`, #661170, ADR-061). AnalysisTemplates in `matinee`, Prometheus at `http://prometheus-server.monitoring.svc.cluster.local`, only the canary pods (`rollouts_pod_template_hash` = the Rollout's `podTemplateHashValue: Latest`), probes and `/metrics` left out; 3 measurements 30 s apart after 30 s, `failureLimit: 1`, `consecutiveErrorLimit: 10` (Prometheus not answering for up to ~5 min delays the check instead of aborting it, ADR-074); fewer than 20 requests (messages) in 2 min → 0 (too little data, passes):

| Template | Used by | Metric | Limit |
| --- | --- | --- | --- |
| `http-canary` (args `service`, `canary-hash`) | user-svc, catalog-svc, booking-svc, payment-svc | share of 5xx in `http_requests_total` | ≤ 5 % |
| | | p95 of `http_request_duration_seconds` | ≤ 2.5 s (catches hangs; the 500 ms SLO is watched by burn-rate alerts) |
| `notification-canary` (arg `canary-hash`) | notification-svc | share of `notifications_total{result="failed"}` | ≤ 5 % |

The plugin acts with the controller's ServiceAccount; Role `argo-rollouts-gatewayapi` in `matinee` allows it get/list/watch/update/patch on `httproutes` only.

Namespaces come from `deploy/platform/namespaces/{base,dev,prod}`: `matinee` (labels `matinee.io/gateway-access: "true"`, PSS enforce + warn `restricted` `v1.37`) and `data` (PSS enforce + warn `restricted` `v1.37`), each with its NetworkPolicies (`network-policies-matinee.yaml`, `network-policies-data.yaml`, #661190, ADR-071) in the same Application (wave -2), so no pod runs before its rules exist. In DEV the `default` ServiceAccount of `matinee` carries `imagePullSecrets: ecr-pull` (renewed by Jenkins, #661152); PROD pulls with the instance role. Every Secret the apps read has the same name and keys in DEV and PROD (`user-svc-db`, `catalog-svc-db`, `booking-svc-db`, `payment-svc-db`, `redis-password`, `rabbitmq-password`, `jwt-private-key`, `jwt-public-key`). DEV only: Mailpit (`deploy/platform/mailpit`, SMTP 1025) receives notification-svc's e-tickets. The catalog seed runs as a Job at every sync and nightly (00:10 Asia/Dhaka) as a CronJob, because it covers the next 8 days only.

Labels: `app.kubernetes.io/name`, `app.kubernetes.io/part-of: matinee`, `app.kubernetes.io/component` (`frontend` / `api` / `worker` / `database` / `queue` / `cache` / `job`), `app.kubernetes.io/version` (image tag).

Data stores (ADR-047, details in `deploy/platform/README.md`): synced by Argo CD (Application `data`, wave 0). One StatefulSet (1 replica) and one headless Service each, so clients use `<store>.data.svc.cluster.local`. Volumes on k3s `local-path`; Secrets keep the `.env` key names.

| Store | Address | Volume | Memory req / limit | Secret (keys) |
|---|---|---|---|---|
| PostgreSQL `postgres:18.7-alpine3.24` | `postgres.data.svc.cluster.local:5432` | 2Gi | 128 / 256 MiB | `postgres-passwords` (`POSTGRES_PASSWORD`, `USER_SVC_DB_PASSWORD`, `BOOKING_SVC_DB_PASSWORD`, `PAYMENT_SVC_DB_PASSWORD`, `ETL_READER_DB_PASSWORD`) |
| MongoDB `mongo:8.0.38-noble` | `mongo.data.svc.cluster.local:27017` | 1Gi | 256 / 384 MiB | `mongo-passwords` (`MONGO_ROOT_PASSWORD`, `CATALOG_SVC_DB_PASSWORD`) |
| Redis `redis:8.12.0-alpine3.23` | `redis.data.svc.cluster.local:6379` | none (ADR-007) | 32 / 64 MiB | `redis-password` (`REDIS_PASSWORD`) |
| RabbitMQ `rabbitmq:4.4.1-management-alpine` | `rabbitmq.data.svc.cluster.local:5672` (AMQP), `:15672` (API/UI) | 1Gi | 128 / 256 MiB | `rabbitmq-password` (`RABBITMQ_PASSWORD`; login `matinee`) |

DEV Secrets are SealedSecrets in `deploy/platform/secrets/dev/`, written by `scripts/seal-dev-secrets.sh` from the git-ignored `.env` and `keys/` (ADR-020, ADR-052). PROD Secrets come from External Secrets (chart 2.15.0, namespace `platform`): `deploy/platform/secrets/prod/` holds `ClusterSecretStore aws-ssm` (Parameter Store, us-east-1, instance role through IMDS) and 12 `ExternalSecret`s with the same names and keys as DEV, refreshed hourly; `scripts/put-prod-secrets.sh` writes the SSM values from `.env` and `keys/` (ADR-053). PROD pulls images with the kubelet's `ecr-credential-provider` v1.37.1 (installed by `install-k3s.sh` in `/var/lib/rancher/credentialprovider/`, instance role), so it has no pull Secret. PROD's data-generator calls the gateway at `https://traefik.kube-system.svc.cluster.local` and trusts the gateway certificate from ConfigMap `matinee/matinee-gateway-ca` (`SSL_CERT_FILE`; the certificate names that host, ADR-053). The Job `rabbitmq-import-definitions` imports `definitions.json` once the broker answers (ADR-043); sync waves put it before the services.

**GitOps bootstrap (ADR-016, ADR-051).** `infra/bootstrap/install-argocd.sh` (DEV: Vagrant provisioner `argocd`; PROD: first boot) loads the DEV Sealed Secrets key into `kube-system`, stores the read-only deploy key as repository Secret `repo-matinee`, installs Argo CD through a k3s `HelmChart`, and creates the root Application `root` → `deploy/argocd/<env>/`. The root holds one child Application per component, ordered by sync waves: -3 Sealed Secrets (DEV) / External Secrets (PROD), Argo Rollouts; -2 namespaces, gateway; -1 secrets; 0 data; 1 Mailpit, Argo CD route (DEV only); 2 the eight app overlays (since #661180: DEV 18 child Applications, PROD 17, each plus root). A health check on Applications makes each wave wait until the previous one is Healthy. Every child: auto-sync, self-heal, prune, retry with backoff. Argo CD compares with a server-side diff. DEV UI: http://argocd.matinee.local (user `admin`, password in Secret `argocd-initial-admin-secret`).

### 3.2 PROD on AWS

```mermaid
flowchart TB
    user([Customer]) -->|443 / 80| sg
    subgraph aws["AWS us-east-1"]
      subgraph vpc["VPC trainee-&lt;id&gt;-matinee-vpc-main"]
        subgraph pub["Public subnet trainee-&lt;id&gt;-matinee-subnet-public-a"]
          sg["SG trainee-&lt;id&gt;-matinee-sg-app<br/>in: 80, 443 only"]
          ec2["EC2 t3a.medium trainee-&lt;id&gt;-matinee-ec2-app-01<br/>k3s · IMDSv2 · no SSH"]
          sg --- ec2
        end
        s3ep["S3 gateway endpoint"]
      end
      ecr[(ECR)]
      s3[(S3: iac-state · backup · data-raw)]
      ssm[(SSM Parameter Store)]
      cw[(CloudWatch Logs + alarms)]
      sns[(SNS email)]
      sched[EventBridge Scheduler<br/>start 09:00 / stop 19:00]
    end
    ec2 --> ecr
    ec2 --> s3ep --> s3
    ec2 --> ssm
    ec2 --> cw
    ec2 --> sns
    sched --> ec2
    ec2 -->|push daily file| dbx[(Databricks Free Edition)]
```

| Item                     | Design                                                                                                                                                                 |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| VPC                      | `10.19.0.0/16` (assigned); one public subnet `10.19.1.0/24` in `us-east-1a` (offers `t3a.medium`); internet gateway; own route table `-rt-public` (0.0.0.0/0 → IGW) associated with the subnet; free S3 gateway endpoint on that route table (default allow-all policy: ECR layers come from an AWS S3 bucket). Terraform: `infra/terraform/prod/network.tf` |
| Why public subnet        | No NAT gateway allowed, and customers must reach the app. Exposure is limited by the security group                                                                    |
| Security group           | Inbound 80 and 443 from anywhere. No 22, no 6443. Outbound all. Rules are inline blocks (ADR-048)                                                                      |
| Admin access             | SSM Session Manager (shell) and SSM port forwarding (`kubectl`, Argo CD, Prometheus for the laptop Grafana)                                                                                      |
| Instance                 | `t3a.medium`, Ubuntu 24.04 (pinned AMI `ami-0f3cf53976cd62294`), IMDSv2 required (hop limit 2 so pods can use the instance role), CPU credits `unlimited` (ADR-054: in `standard` mode the first boot stalled at the baseline; surplus CPU billed at $0.05/vCPU-h, watched with `CPUSurplusCreditsCharged`), detailed monitoring off. Terraform: `infra/terraform/prod/compute.tf` (ADR-050) |
| Storage                  | gp3 root 20 GB (OS, k3s, images) + gp3 data 10 GB mounted at `/mnt/data` (all PVCs, local-path folder `/mnt/data/local-path`) (ADR-033: the policy allows gp3 ≤ 30 GB per volume; 30 GB in total). Both encrypted with the AWS-managed `aws/ebs` key; the data volume is a separate resource that survives a server rebuild and is formatted only when empty (ADR-050) |
| Swap                     | 2 GiB swap file `/swapfile` (user-data); kubelet `--fail-swap-on=false` (k3s default)                                                                                  |
| First boot               | user-data (`user-data.sh.tftpl`): mount the data volume, swap, then the embedded `install-k3s.sh` with `MATINEE_ENV=prod`, the private IP and `STORAGE_PATH` (adds the ECR credential provider and the gateway certificate), AWS CLI 2.43.6 (pinned, SHA-256), the Argo CD deploy key read from SSM into `/run`, and the embedded `install-argocd.sh` (`MATINEE_ENV=prod`) → Argo CD syncs `deploy/argocd/prod`. Both scripts embedded with `base64gzip()` (16 KB limit). Runs once; changes reach PROD only by `terraform apply -replace=aws_instance.app` (ADR-050) |
| Public IP                | Auto-assigned, changes on every start. Read with `aws ec2 describe-instances`; a boot script publishes it to SNS once the topic exists (Phase 3). Not in SSM: the boundary gives roles no `ssm:PutParameter` (ADR-049) |
| Start/stop               | EventBridge Scheduler (`ec2:StartInstances` / `ec2:StopInstances`), start 09:00 on the listed working days only (21–24, 28–29 Dec; no start on the 25 Dec holiday, ADR-069), stop 19:00 Mon–Fri, Asia/Dhaka (`scheduler.tf`, ADR-056)                                                                                |
| Self-healing after start | k3s is a systemd unit; data on the data volume; readiness probes + connection retries order the startup                                                                |
| Watchdog                 | Two CloudWatch alarms on the EC2 status checks (`infra/terraform/prod/watchdog.tf`, ADR-064): `-alarm-ec2-system` (`StatusCheckFailed_System` 2 min → recover to a healthy host) and `-alarm-ec2-instance` (`StatusCheckFailed_Instance` 3 min → reboot); both email `-sns-alerts` on ALARM and OK; missing data (server stopped) counts as OK; each alarm description links to its runbook entry (`06-runbook.md` §7.13, §7.14) |
| IAM                      | Every role has the 5 tags and permissions boundary `BJIT-ACADEMY-YSD6-DEVOPS-CLOUD-TRAINEES-BOUNDARY`. The `Owner` tag is required: the boundary matches resources against `${aws:PrincipalTag/Owner}` |
| Academy policies         | ADR-048: tags in every create call, never change untagged resources (the VPC's main route table, default SG and NACL stay unmanaged), names `trainee-30246-*` / `/trainee-30246/*`, `t3a.medium` and gp3 ≤ 30 GB only, S3 gateway endpoints only. Items the boundary rules out (public IP in SSM, EBS snapshots + prune Lambda, `role-ci`): ADR-049 |

IAM roles:

| Role                                                | Trusted by             | Permissions                                                                                                                                                                                                                       |
| --------------------------------------------------- | ---------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `trainee-30246-matinee-role-ec2` (profile `-profile-ec2`) | EC2                    | ECR pull (`-ecr-*`); SSM read `/trainee-30246/matinee/*`; CloudWatch Logs write to `/trainee-30246/matinee/*`; SNS publish to the alerts topic; S3 read/write on the backup bucket; Session Manager agent actions; `sts:AssumeRole` on the export role. Inline policy `-policy-ec2` |
| `trainee-30246-matinee-role-export`                 | role-ec2 only          | S3 write to `data-raw` bucket; SSM read `databricks-token` only. Inline policy `-policy-export`                                                                                                                                   |
| `trainee-30246-matinee-user-ci` (IAM **user**, not a role) | — (Jenkins on the DEV VM uses its access key) | ECR login + push/pull on `-ecr-*` only; boundary + 5 tags; inline policy `-policy-ci`. The access key is made by hand, outside Terraform, and kept only in Jenkins (ADR-049, ADR-051). Replaces the planned `role-ci` |
| `trainee-30246-matinee-role-scheduler`              | EventBridge Scheduler (own account only) | Start/stop the one instance. No snapshots: the boundary has no `ec2:CreateSnapshot` (ADR-049). Inline policy `-policy-scheduler`                                                                                |

---

## 4. Delivery: code to PROD

```mermaid
flowchart LR
    dev([You]) -->|commit A: code| gh[(GitHub monorepo)]
    gh -->|poll| j[Jenkins<br/>DEV VM]
    j -->|lint · unit · gitleaks · Semgrep · build · Trivy| j
    j -->|push :sha| ecr[(ECR)]
    j -->|commit B: deploy/apps/svc/overlays/dev| gh
    gh -->|Argo CD DEV syncs| devk[DEV k3s]
    j -->|smoke tests| devk
    j -->|approval input| j
    j -->|commit C: same tag in overlays/prod| gh
    gh -->|Argo CD PROD syncs| prodk[PROD k3s<br/>Argo Rollouts canary]
```

1. Pull request → the engineer reviews and merges it. Branches are not built (ADR-057); run the service's tests locally first.
2. Merge to `main` → Jenkins (job `services`, `ci/pipelines/services.Jenkinsfile`, ADR-057) runs **gitleaks** over the commits since its last successful build, then **lint, unit tests, Semgrep, Docker build, Trivy** (a fixable HIGH/CRITICAL finding stops the build, ADR-066) for each service whose tag is not in ECR yet, and pushes `…-ecr-<service>:<git-short-sha>` to ECR (tags immutable; the tag is the last commit that changed the service's folder). Every tool runs in its own pinned container.
3. Jenkins commits the new tags into `deploy/apps/<service>/overlays/dev/kustomization.yaml` and pushes straight to `main` with its deploy key: one commit for all services of the build, `refs #<ticket> deploy dev <service> <sha>[, …]` (ADR-058). A service whose tag is already in ECR but not in the PROD overlay (an earlier build stopped before PROD) is promoted again in the same way without a build, so a re-run finishes the promotion (ADR-067).
4. Argo CD in DEV sees Git ≠ cluster and syncs. Jenkins reads the Argo CD Application (read-only Role in `argocd`) until it lists the new image and is Synced + Healthy (for the CronJobs: Synced + Healthy at the DEV commit), max 15 min. Degraded for 3 checks in a row stops the build at once as failed, with the reason and the retry command (runbook §11, ADR-074). Then it smoke-tests DEV through the gateway: `GET /` 200 (frontend), `/api/catalog/movies` 200, `/api/users/me` and `/api/booking/bookings` 401 without a token; services without a route rely on Healthy.
5. Jenkins `input` step: **"Deploy <service> <sha>[, …] to PROD?"** → approver clicks Deploy to PROD (30 min, then the build aborts and PROD is unchanged).
6. Jenkins commits the **same tags** into the prod overlays (`refs #<ticket> deploy prod …`).
7. Argo CD in PROD syncs; Argo Rollouts runs a canary **20 % → 50 % → 100 %** with Prometheus analysis (error rate, p95 latency) between steps. For services behind the gateway it moves traffic by changing the weights in the service's `HTTPRoute` (Gateway API plugin); payment-svc and notification-svc use a replica-based canary. Failure → automatic abort and all traffic back to the stable version. Afterwards `git revert` the prod commit so Git matches.

Rules:

- Jenkins only builds a service when its folder (`services/<service>/**`, `tools/data-generator/**`) changed; commits touching only `deploy/` or `docs/` run gitleaks and build nothing (no loop).
- Jenkins never runs `kubectl` against PROD; PROD only changes through Git.
- Argo CD auto-sync with self-heal and prune on; manual cluster changes are reverted. Every Application applies server-side (`ServerSideApply=true`), so a field removed from Git, e.g. by a `git revert`, is removed from the cluster too (ADR-068). Exceptions (`ignoreDifferences` + `RespectIgnoreDifferences`): fields Argo Rollouts owns, i.e. the `rollouts-pod-template-hash` selector it adds to the stable and canary `Service` (field manager `rollouts-controller`, from #661154) and the `HTTPRoute` backend weights during a canary (`jqPathExpressions: .spec.rules[].backendRefs[].weight` on the four routed Applications, #661170).
- App manifests: Kustomize `base` + `overlays/{dev,prod}`. Third-party components: pinned Helm charts with their values inside the Argo CD Application (Sealed Secrets), or a pinned release manifest through Kustomize (Argo Rollouts).
- Jenkins itself is code: Configuration as Code (`casc.yaml`), jobs defined in the repo, run with Docker Compose on the VM. GitHub can't reach the laptop, so the `services` job polls `main` every 5 minutes (no webhooks).

---

## 5. Observability

| Need         | Implementation                                                                                                                                                                         |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Metrics      | Prometheus (plain `prometheus` chart, ADR-060; retention 7 days capped at 1 GB, scrape 30 s) in both clusters: our five services' `/metrics`, RabbitMQ (`/metrics/per-object`), cAdvisor container CPU/memory, node-exporter, kube-state-metrics. Values `deploy/platform/monitoring/` |
| Dashboards   | Grafana on the laptop (WSL, Docker; ADR-044) with one datasource per environment (DEV directly, PROD through SSM): platform overview, one per service (RED: rate, errors, duration), SLO, RabbitMQ queue depth                                                                                   |
| Logs         | Fluent Bit → CloudWatch Logs `/trainee-30246/matinee/<service>` (7 days) in PROD                                                                                                       |
| Alerts       | Alertmanager → SNS topic `trainee-30246-matinee-sns-alerts` (email; `infra/terraform/prod/alerts.tf`, address in the ignored `terraform.tfvars`), published as role-ec2 through the instance metadata, no key. DEV → Mailpit (`mailpit.matinee.svc:1025`). One route: grouped by alert + namespace, first email after 30 s, resolved messages on, repeat every 4 h; subject `[FIRING] <alert> (<env>)` or `[RESOLVED] …` (ADR-062). Every rule has a `runbook_url` annotation to its entry in `06-runbook.md` §7; the PROD email prints it as *Runbook* (#661197) |
| Watchdog     | CloudWatch alarms on the EC2 status checks, system → recover, instance → reboot, both → SNS email (covers "the whole server is down", which in-cluster alerting can't report; ADR-064) |
| SLO 1        | Availability: 99.5 % of booking API requests (`/api/booking/*`) return non-5xx, measured over operating hours, 7-day window                                                            |
| SLO 2        | Latency: 95 % of booking API requests complete in < 500 ms                                                                                                                             |
| SLO alerts   | Multi-window burn-rate alerts generated with Sloth v0.16.0 (ADR-063): spec `deploy/platform/monitoring/slo/booking-svc.yaml`, 7-day windows `slo/windows/7d.yaml`, `slo/generate.sh` (WSL, Docker) writes `prometheus-values-slo.yaml` (`serverFiles."recording_rules.yml"`, third values file of both monitoring Applications; never edited by hand). Alerts `BookingApiErrorBudgetBurn` and `BookingApiLatencyBudgetBurn`: page (`critical`) at burn 13.44 over 1 h + 5 min or 3.5 over 6 h + 30 min, ticket (`warning`) at 1.4 over 1 d + 2 h or 0.98 over 3 d + 6 h. Counted: `service="booking-svc"`, `route=~"/api/booking/.*"`; latency = `_count` − `_bucket{le="0.5"}`. Windows without requests record no sample (`or vector(0)` / `> 0`). Grafana dashboard `slo.json` |
| Other alerts | In `serverFiles.alerting_rules.yml` of the shared values (ADR-062): ServiceNotServing (a matinee Service with no pod answering `/metrics`, 2 min), PodCrashLooping, DeploymentUnavailable, StatefulSetUnavailable, DeadLetterQueueNotEmpty, QueueGrowing (> 20 ready and rising), DiskAlmostFull > 80 %, NodeMemoryHigh > 90 %, ContainerMemoryNearLimit > 90 %, JobFailed (covers backup and export jobs, last hour) |

---

## 6. Reliability, backup and recovery

| Item                     | Design                                                                                                                                                                                           |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Logical backups          | CronJob `backup` (namespace `data`, PROD only), 18:30 Asia/Dhaka Mon–Fri: `pg_dump -Fc` of `users`, `bookings`, `payments` + `mongodump` of `catalog` → `s3://trainee-30246-matinee-s3-backup/postgres/date=YYYY-MM-DD/<db>.dump`, `…/mongo/date=YYYY-MM-DD/catalog.archive.gz` (UTC date); init containers `postgres:18.7-alpine3.24`, `mongo:8.0.38-noble`, upload `amazon/aws-cli:2.44.5` with `role-ec2`. Bucket in `state-bootstrap` (outlives `prod`), no versioning, lifecycle deletes after 14 days. A failed run fires `JobFailed` (ADR-070) |
| Restore                  | Suspended CronJob `restore` in `data` (PROD only, same Application, label `app.kubernetes.io/name: backup` so the backup's NetworkPolicies apply): `kubectl -n data create job --from=cronjob/restore <name>` downloads the newest dumps (or `RESTORE_DATE`), drops and recreates each database in `STORES` with `pg_restore --create`, prints row counts, and replaces the catalog with `mongorestore --drop` (ADR-072) |
| Volume backups           | None scheduled: the boundary has no `ec2:CreateSnapshot` (ADR-049). The engineer takes a manual snapshot before a risky change. Losing the data volume = restore the latest dumps |
| Not backed up            | Redis (holds are temporary by design); RabbitMQ (in-flight messages only; durable on disk)                                                                                                       |
| Restore drills           | (1) Restore one database from S3 into the running cluster. (2) Full rebuild: `terraform destroy` → `terraform apply` → Argo CD re-syncs → restore data. Timed → RTO                              |
| Targets and measured     | RPO ≤ 24 h (daily backup); RTO ≤ 30 min for full rebuild. Measured 22 Dec (#661187). Drill 1: one database (`bookings`, 474 rows) restored from S3 in 36 s (2 min 27 s outage from the drop, operator included), 0 rows lost against the backup. Drill 2: full rebuild (21 resources destroyed and made again) and restore of all four stores, about 15 min from `terraform destroy` (08:14 UTC) to every Application Healthy with the data back (at most 15 min 21 s; restore Job 52 s), 0 rows lost against a backup taken 9 min before. RPO = time since the last backup: up to 24 h on working days with the 18:30 schedule |
| Runbook                  | `06-runbook.md` (#661197): access (SSM shell, port forwards to Prometheus, Argo CD, RabbitMQ), start and stop, public IP, a release, Trivy re-scan of the PROD tags and roll back, rebuild, dashboards and logs (§1–6); one entry per alert, 12 rules and 2 watchdog alarms, each with what to check and what to do (§7); the SLOs and how they are measured, secret rotation (§8); the data job, stopping a service on purpose, a release that stops in DEV (§9–11) |
| Recovery plan            | `07-recovery.md` (#661198): backup check, backup by hand and restore commands (§1); one plan per scenario with detection, steps, RTO and RPO (§2: app pod, data store pod, consumer stopped, database lost, server hung, full rebuild, bad release, failed backup); full-rebuild and bad-release steps (§2.1, §2.2); drill and failure-test results against the targets (§3). Not covered: loss of the region or account; bad data older than the 14 days of backups |
| Failure tests            | Delete app pods; kill PostgreSQL pod; stop notification-svc while bookings continue (messages wait in queue); kill RabbitMQ; reboot the instance; bad release → automatic rollback; full rebuild. Measured 23 Dec in PROD (#661188), no booking lost in any test: one of two booking-svc pods deleted → 1 request lost; the only user-svc pod → 6.5 s outage; PostgreSQL pod → 18.3 s; notification-svc stopped → bookings continued, the events waited in the queue and were delivered within 38 s of it coming back (ServiceNotServing and QueueGrowing emails); RabbitMQ pod → bookings continued, the outbox sent the waiting events 32 s after the kill; server reboot → 105 s outage, every Application Healthy within about 4 min; bad release rolled back by itself in about 90 s (17 Dec, #661171). After the #664523 fixes (re-test 23 Dec): PostgreSQL pod killed → seat map 13 × 503, 0 × 500 (before 11 × 500); each outbox event sent once with two relays. Report: `07-recovery.md` §3.1 |
| Known limit              | Single node: a server failure is a full outage until auto-recover or rebuild (a reboot: 105 s, 23 Dec). Documented in the release declaration                                                                              |

---

## 7. Security

| Area         | Measure                                                                                                                                                                                                                                                                                                                                             |
| ------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Secrets      | Never in Git or images. PROD: SSM Parameter Store `/trainee-30246/matinee/<name>` (SecureString, `alias/aws/ssm`; `postgres-password`, `user-svc-db-password`, `booking-svc-db-password`, `payment-svc-db-password`, `etl-reader-db-password`, `mongo-root-password`, `catalog-svc-db-password`, `redis-password`, `rabbitmq-password`, `jwt-private-key`, `jwt-public-key`, `databricks-token`, `github-deploy-key-argocd` (ADR-051); created by `infra/terraform/prod/ssm.tf` with a placeholder, real values set by hand with `put-parameter --overwrite`) → External Secrets Operator → Kubernetes Secrets. DEV: Sealed Secrets (only encrypted secrets in Git). gitleaks in CI                                                                                                                                             |
| Network      | Only 80/443 public. Kubernetes API, Argo CD, Prometheus private. NetworkPolicies in `matinee` and `data` (ADR-071, table below): default deny in and out, DNS to CoreDNS for every pod, then one policy per component. Proof: `scripts/check-network-policies.sh` |
| Identity     | Per-service database logins; payment-svc reachable only from booking-svc; JWT RS256, private key only in user-svc                                                                                                                                                                                                                                   |
| AWS          | Least-privilege roles with the boundary; no SSH (Session Manager); IMDSv2; S3 buckets private, block public access, SSE-S3 encryption                                                                                                                                                                                                               |
| Workloads    | Non-root, read-only root FS, no privilege escalation, capabilities dropped, PSS `restricted` enforced on `matinee` and `data`                                                                                                                                                                                                                       |
| Supply chain | Pinned base images, Trivy image scan (a fixable HIGH/CRITICAL finding fails the build, report kept with the build, ADR-066), Semgrep, gitleaks, immutable ECR tags. ECR scans nothing: the account's registry setting (shared, not ours) takes precedence over `scanOnPush`; the PROD tags are scanned again with Trivy before a release (ADR-075) |
| Review       | 23 Dec (#661191, ADR-075): IAM (boundary, tags, one inline policy each, `terraform plan` no changes), security group 80/443, buckets, SSM SecureString, gitleaks over the whole history and Trivy on the 8 PROD images all clean. Third-party namespaces (`argo-rollouts`, `kube-system`, `monitoring`, `platform`) stay without our NetworkPolicies: nothing there is reachable from outside, and their pods reaching `role-ec2` through the metadata service is an accepted risk |
| Data privacy | Exports contain user IDs only, no names/emails/phones; card numbers never stored (last 4 only)                                                                                                                                                                                                                                                      |

Allowed connections (#661190, ADR-071; pod ports, as the policies see them; everything else is dropped):

| From | To | Port |
| --- | --- | --- |
| every pod in `matinee` and `data` | CoreDNS (`kube-system`) | 53 UDP/TCP |
| Traefik (`kube-system`) | frontend, user-svc, catalog-svc, booking-svc; Mailpit UI (DEV) | 8080; 8025 |
| Prometheus server (`monitoring`) | user-, catalog-, booking-, payment-, notification-svc; RabbitMQ exporter | 8080; 15692 |
| booking-svc | catalog-svc, payment-svc; PostgreSQL; Redis; RabbitMQ | 8080; 5432; 6379; 5672 |
| user-svc, payment-svc | PostgreSQL | 5432 |
| catalog-svc, catalog-seed | MongoDB | 27017 |
| notification-svc | RabbitMQ; Mailpit (DEV) | 5672; 1025 |
| Alertmanager (`monitoring`, DEV) | Mailpit | 1025 |
| data-export | PostgreSQL; catalog-svc; IMDS `169.254.169.254`; internet except private ranges (STS, S3, SSM, Databricks) | 5432; 8080; 80; 443 |
| data-generator | Traefik | 8000, 8443 |
| backup (`data`) | PostgreSQL; MongoDB; IMDS; internet except private ranges (S3) | 5432; 27017; 80; 443 |
| rabbitmq-import-definitions (`data`) | RabbitMQ management API | 15672 |

Not fenced: `kube-system`, `monitoring`, `platform`, `argocd`, `argo-rollouts` (third-party charts that talk to the API server and AWS). Kubelet probes come from the node and are always allowed.

---

## 8. Data flow (must-have 8)

```mermaid
flowchart LR
    gen[data-generator<br/>CronJob] -->|public API| app[booking-svc / catalog-svc]
    app --> pg[(Postgres bookings)]
    exp[data-export CronJob<br/>18:00 Mon–Fri] -->|etl_reader, updated_at window| pg
    exp -->|GET shows?date| cat[catalog-svc]
    exp -->|CSV, never modified| raw[(S3 data-raw<br/>bookings/date=…<br/>shows/date=…)]
    exp -->|Files API| vol[(Databricks UC volume)]
    exp -->|Jobs API run-now date=…| job[Databricks job]
    job --> bronze[bronze] --> silver[silver<br/>MERGE + checks] --> gold[gold] --> dash[AI/BI dashboard]
    job -->|failure email| mail([Client email])
```

| Step              | Design                                                                                                                                                                                                                                   |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Generate          | `data-generator` CronJob creates users and bookings through the public API during working hours (DEV and PROD). `User-Agent: matinee-data-generator/<version>` + fresh `X-Request-ID` on every call (ADR-026). Outcomes: mostly `CONFIRMED`, `DECLINE_RATE` (5 %) declined → `FAILED` rows, `ABANDON_RATE` (10 %) holds released. Exit 1 when more than half the attempts got 5xx / no answer (business outcomes never fail it). Env vars and details: tools/data-generator/README.md |
| Extract           | `data-export` CronJob (`data/export`, `deploy/apps/data-export`), 18:00 Asia/Dhaka Mon–Fri (after the generator's 17:30 run, ADR-065), parameter `EXPORT_DATE` (empty = today); bookings where `updated_at` falls on that Dhaka day, read-only transaction as `etl_reader` (Secret `data-export-db`); shows of that date with capacity from catalog-svc |
| Raw               | `s3://trainee-30246-matinee-s3-data-raw/bookings/date=YYYY-MM-DD/bookings.csv`, `/shows/date=YYYY-MM-DD/shows.csv` and `/manifest/date=YYYY-MM-DD/manifest.json` (row counts and sums, written last). Written as `role-export` (assumed from role-ec2, ADR-031) with `IfNoneMatch: *`, so S3 refuses to replace a file: never edited or deleted (ADR-065) |
| Send              | Same files uploaded to the Unity Catalog volume `/Volumes/workspace/matinee/landing/...` via the Databricks Files API (token from SSM, read with role-export), then the job `matinee-daily` (found by name) is started with `date` |
| Clean             | bronze (as loaded, all text; `REPLACE WHERE export_date`) → silver (types fixed, de-duplicated by `booking_id`, MERGE on business key; newer `updated_at` wins). Tables in `workspace.matinee`, listed in data/databricks/README.md |
| Checks            | Not empty (or recorded reason); no duplicate `booking_id`; required fields present; no negative amounts, no future dates, status in known list; row counts and sums match the export manifest. 14 checks, results per day in table `data_checks`. Any failure fails the job and blocks gold |
| Report            | gold (rebuilt from silver on every run): `gold_daily_movie_sales` (tickets, revenue per movie), `gold_daily_show_occupancy` (sold ÷ capacity), `gold_daily_kpis`; AI/BI dashboard "Matinee daily bookings" |
| Alert             | Databricks job failure notification by email (which day, which step, why); export job failure → Prometheus metric → SNS                                                                                                                  |
| Re-run / backfill | Run with any `date`; MERGE makes it idempotent. Proven 22 Dec (#661193): a broken 18 Dec file (one amount negative) failed 2 checks in silver, gold was skipped and kept its numbers, failure email arrived; with the right file 18 Dec ran twice with identical silver and gold; 15 Dec backfilled by `EXPORT_DATE` (81 bookings, 14/14 checks)                                                                                                                                                                                           |
| Rebuild           | Drop silver/gold and rebuild from raw (proven 22 Dec, #661194: 9 tables dropped, 4 days rebuilt in 3 min 42 s of job time, every silver and gold row identical; runbook §9.5)                                                                                                                                                                                      |
| As code           | Databricks Asset Bundle in `data/databricks`, deployed with the Databricks CLI                                                                                                                                                           |
| Secret            | Databricks token in SSM `/trainee-30246/matinee/databricks-token`                                                                                                                                                                        |
| DEV               | CronJob suspended; a manual run writes the files into the pod only (`RAW_TARGET=local`), no MinIO (ADR-065). S3 and Databricks only in PROD (`RAW_TARGET=s3`, `DATABRICKS_ENABLED=true`) |

---

## 9. Resource budget (PROD, ~3.6 GiB usable)

| Component                                                    | Memory limit target                                                                                   |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| OS + k3s + Traefik + CoreDNS + metrics-server                | ~650 MiB                                                                                              |
| Argo CD (trimmed) + Argo Rollouts (controller limit 768 MiB for sync peaks) | ~450 MiB                                                                                              |
| External Secrets                                             | ~80 MiB                                                                                               |
| PostgreSQL                                                   | 256 MiB                                                                                               |
| MongoDB (WiredTiger cache 0.25 GB)                           | 384 MiB                                                                                               |
| Redis                                                        | 64 MiB                                                                                                |
| RabbitMQ (`vm_memory_high_watermark` set)                    | 256 MiB                                                                                               |
| Services (booking ×2, catalog ×2, others ×1) + frontend      | ~450 MiB                                                                                              |
| Prometheus + Alertmanager + exporters + Fluent Bit           | ~550 MiB                                                                                              |
| **Total**                                                    | **~3.15 GiB** — measured in week 2; Grafana runs on the laptop, not here (ADR-044)                     |

**Measured on PROD, 11 Dec (#661156), after a rebuild from code, no monitoring yet:**
- The node: `kubectl top node` 2764 MiB (71 %) after the server rebuild and 2793 MiB (72 %) after the network rebuild. The first boot of #661155 measured 3035 MiB (78 %); the difference is page cache.
- Largest pods (working set): argocd-application-controller 235 MiB, mongo 117, rabbitmq 86, postgres 55, argocd-repo-server 52, payment-svc 51, argocd-server 45, External Secrets (3 pods) 119 in total, catalog-svc 2 × ~42, traefik 36, notification-svc 34, argo-rollouts 29, metrics-server 27.
- CPU: 549m right after the rebuild, about 22 % of the instance in steady state (CloudWatch, 30-min average). The t3a baseline is 20 %, so the small surplus is paid from earned credits (ADR-054).

That leaves ~1.1 GiB of headroom. It is not enough for a full kube-prometheus-stack (the ~550 MiB row above was planned for Prometheus, Alertmanager, exporters and Fluent Bit together, and canary steps add pods for a short time). Week 3 therefore uses the plain `prometheus` chart without the operator (ADR-060, #661173): limits server 384 MiB, Alertmanager 64, kube-state-metrics 96, node-exporter 48; Fluent Bit (ADR-059) measured 6 MiB on 16 Dec.

## 10. Cost (estimate, ~220 running hours/month)

| Item                                        | USD / month |
| ------------------------------------------- | ----------- |
| EC2 `t3a.medium` compute                    | ~8–10       |
| EBS gp3 30 GB (billed while stopped)        | ~2.5–3      |
| Public IPv4 while running                   | ~1.1        |
| CPU above the t3a baseline (`unlimited` credits, ADR-054) | ~0.1–1 (boot/start spikes; worst case 1.6 vCPU × $0.05/h) |
| S3, ECR, CloudWatch, SNS                    | ~1–2        |
| **Total**                                   | **~13–16**  |

Checked in Cost Explorer twice a week (filtered by tag `Owner`). Measured (#661196): 4.94 USD for 1–23 Dec, about 13 USD a month on the schedule. Actual cost so far, the monthly figures (on the schedule and always on), the savings per choice and the destroy at handover: `08-cost-report.md` (#661196).

---

## 11. Repository layout

```
matinee/
├── CLAUDE.md
├── README.md
├── docs/                      client documents (Documentation Guideline names) and engineering notes
│   ├── 01-brd.md … 04-technical-specification.md   BRD, WBS, project plan, technical specification
│   ├── 06-runbook.md … 09-release-declaration.md    runbook, recovery plan, cost report, release declaration (W4)
│   ├── redmine-plan.md        every Redmine ticket with dates and descriptions
│   ├── diagrams/              architecture diagram (.drawio source + .png)
│   ├── adr/                   decision records, one file each (README.md = index)
│   ├── ARCHITECTURE.md        this file
│   ├── BUILD_PLAN.md          order of work, status, open items
│   └── WORKFLOW.md            how Claude Code is used on this project
├── services/
│   ├── frontend/
│   ├── user-svc/
│   ├── catalog-svc/           includes the catalog seed (`npm run seed`, ADR-036)
│   ├── booking-svc/
│   ├── payment-svc/
│   └── notification-svc/
├── tools/
│   └── data-generator/
├── data/
│   ├── export/                daily export job
│   └── databricks/            Asset Bundle
├── deploy/
│   ├── apps/<service>/{base,overlays/{dev,prod}}/   base: Rollout, Services, ConfigMap, HTTPRoute; image tag per overlay
│   ├── platform/              gateway, data stores, monitoring values, secrets, rollouts, network policies (README.md)
│   │   ├── namespaces/        `matinee` and `data` (base); DEV adds the ECR pull Secret to the default ServiceAccount
│   │   ├── gateway/           `matinee-gateway` (base: http; prod: + https)
│   │   ├── argo-rollouts/     Argo Rollouts v1.10.2 release manifest + pinned image + limits + Gateway API plugin
│   │   ├── canary-analysis/   AnalysisTemplates + Role for the plugin (namespace matinee, ADR-061)
│   │   ├── mailpit/           DEV mail catcher + its HTTPRoute
│   │   ├── argocd-route/      DEV HTTPRoute argocd.matinee.local
│   │   ├── monitoring/        prometheus chart values (shared + PROD), dev/ HTTPRoute prometheus.matinee.local (ADR-060)
│   │   ├── secrets/dev/       SealedSecrets (scripts/seal-dev-secrets.sh)
│   │   ├── secrets/prod/      ClusterSecretStore aws-ssm + ExternalSecrets (values: scripts/put-prod-secrets.sh)
│   │   ├── data/              kustomization pulling in the four stores (ADR-047)
│   │   ├── postgres/          StatefulSet, Service; init-databases.sh (databases + logins; compose and Kubernetes)
│   │   ├── mongo/             StatefulSet, Service; init-catalog-user.js (catalog_svc login)
│   │   ├── redis/             StatefulSet, Service (no volume)
│   │   └── rabbitmq/          StatefulSet, Service, import Job; rabbitmq.conf, definitions.json, import-definitions.sh
│   ├── grafana/               laptop Grafana: compose file, datasources (DEV, PROD), dashboards (ADR-044)
│   ├── compose/               traefik-routes.yml (local gateway routes = the HTTPRoutes)
│   └── argocd/{dev,prod}/     child Applications of the root app (platform.yaml, apps.yaml)
├── infra/
│   ├── bootstrap/             install-k3s.sh, install-argocd.sh (shared DEV/PROD), Traefik HelmChartConfig
│   ├── dev-vm/                Vagrantfile
│   └── terraform/
│       ├── state-bootstrap/   creates the state, data-raw and backup buckets (local state)
│       └── prod/              network, compute, iam, storage, scheduling, monitoring
├── ci/
│   ├── jenkins/               docker-compose, casc.yaml, plugins
│   └── pipelines/             services.Jenkinsfile (shared pipeline, all components), ecr-pull-secret.Jenkinsfile
├── scripts/
│   └── new-local-secrets.ps1  keys/ (JWT pair) + .env (random passwords) for compose, both git-ignored
├── .env.example               the compose password variables (sample values only)
├── .gitleaks.toml             gitleaks: default rules + two narrow false-positive exceptions (ADR-057)
└── docker-compose.yml         local run of the whole app (README.md "Run locally")
```

Each service folder: source, tests, `Dockerfile` + `.dockerignore`, `README.md` (what it does, endpoints, env vars, how to run/test), and a row in the component table of `ci/pipelines/services.Jenkinsfile` (no Jenkinsfile per service, ADR-057). Python services also have `constraints.txt` (ADR-042); the frontend has `nginx.conf`; the Go services have `healthcheck.go`.

---

## 12. Naming conventions

| Thing                                         | Pattern                                                                                                                                                           | Example                                             |
| --------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| AWS resource name                             | `trainee-30246-matinee-<type>-<role>[-<nn>]`, lowercase, hyphens, < 63 chars                                                                                      | `trainee-30246-matinee-ec2-app-01`                  |
| AWS tags (all 5, via provider `default_tags`) | `Name`, `Owner=trainee-30246`, `Project=matinee`, `Environment=prod`, `CostCenter=bjit-academy-ysd6-devops-cloud-final-project`                                   |                                                     |
| VPC / subnet / SG                             | `-vpc-main`, `-subnet-public-a`, `-sg-app`; internet gateway `-igw-main`, route table `-rt-public`, S3 endpoint `-vpce-s3`                                         |                                                     |
| EBS                                           | `-ebs-root-01`, `-ebs-data-01`                                                                                                                                    |                                                     |
| S3                                            | `-s3-iac-state`, `-s3-backup`, `-s3-data-raw`                                                                                                                     | `trainee-30246-matinee-s3-data-raw`                 |
| ECR                                           | `-ecr-<component>` for `frontend`, `user-svc`, `catalog-svc`, `booking-svc`, `payment-svc`, `notification-svc`, `data-export`, `data-generator`                   | `trainee-30246-matinee-ecr-booking-svc`             |
| IAM role                                      | `-role-<purpose>` (`ec2`, `export`, `scheduler`); its inline policy `-policy-<purpose>`; the instance profile `-profile-ec2` (renamed 11 Dec, Checkpoint 2 review) | `trainee-30246-matinee-role-ec2`                    |
| IAM user                                      | `-user-<purpose>`; its inline policy `-policy-<purpose>` (ADR-049)                                                                                                | `trainee-30246-matinee-user-ci`                     |
| SNS                                           | `-sns-alerts`                                                                                                                                                     |                                                     |
| CloudWatch alarm                              | `-alarm-<what>`: `-alarm-ec2-system`, `-alarm-ec2-instance` (ADR-064)                                                                                              | `trainee-30246-matinee-alarm-ec2-system`            |
| Scheduler                                     | group `-schedgroup-main` (tagged), schedules `-sched-start`, `-sched-stop` (no snapshot schedule, ADR-049)                                                                                                     |                                                     |
| Log group                                     | `/trainee-30246/matinee/<service>`                                                                                                                                | `/trainee-30246/matinee/booking-svc`                |
| SSM parameter                                 | `/trainee-30246/matinee/<name>`                                                                                                                                   | `/trainee-30246/matinee/databricks-token`           |
| Image tag                                     | 7-char git SHA of the source commit (immutable)                                                                                                                   | `booking-svc:a1b2c3d`                               |
| Release tag                                   | `vMAJOR.MINOR.PATCH`; final release `v1.0.0` on 24 Dec                                                                                                            |                                                     |
| Kubernetes objects                            | service name as resource name; namespaces per §3.1; standard `app.kubernetes.io/*` labels                                                                         |                                                     |
| Gateway objects                               | Gateway `matinee-gateway`; HTTPRoute = service name; canary Service `<service>-canary`; TLS Secret `matinee-tls`                                                  | `booking-svc`, `booking-svc-canary`                 |
| Git branch (ADR-039)                          | `<type>/RM-<ticket>-<short-desc>` with type `feature`, `fix`, `infra`, `ci`, `deploy`, `docs`, `data`, `chore`                                                    | `feature/RM-659341-implement-booking-service`       |
| Commit message                                | Redmine reference first, then a short lowercase summary: `refs #<ticket> <summary>` (ADR-045)                                                         | `refs #1234 reject expired holds in booking-svc` |
| Env vars                                      | `UPPER_SNAKE_CASE`                                                                                                                                                | `DATABASE_URL`                                      |
| Redmine Epic                                  | `W<n> <goal>`                                                                                                                                                     | `W2 Put the platform live in DEV and PROD`          |
| Redmine Story / Task subject                  | Verb first, one outcome                                                                                                                                           | `Create the network from code`                      |

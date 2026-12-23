# booking-svc

Seat maps, seat holds (Redis) and bookings (PostgreSQL). It calls catalog-svc for show details and payment-svc to charge the card, and publishes `booking.confirmed` to RabbitMQ through a transactional outbox (ADR-038). Written in Go with standard `net/http`, `pgx` v5, `go-redis` v9, `amqp091-go` and `golang-jwt` (verify only). Same folder layout as user-svc.

## Endpoints

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/api/booking/shows/{showId}/seats` | public | | `200 {showId, layout:{rows,seatsPerRow}, seats:[{id, state}]}`, state `AVAILABLE` / `HELD` / `BOOKED` · `404 NOT_FOUND` · `503 DEPENDENCY_UNAVAILABLE` |
| POST | `/api/booking/holds` | JWT | `{showId, seats:["C5","C6"]}` | `201 {holdId, expiresAt}` · `400 VALIDATION_ERROR` · `404 NOT_FOUND` · `409 SEAT_TAKEN` |
| DELETE | `/api/booking/holds/{holdId}` | JWT | | `204` · `404 NOT_FOUND` (unknown, expired or someone else's) |
| POST | `/api/booking/bookings` | JWT | `{holdId, cardNumber}` | `201` booking (`CONFIRMED`) · `400` · `402 PAYMENT_DECLINED` · `404 NOT_FOUND` · `409 HOLD_EXPIRED` / `SEAT_TAKEN` · `503 DEPENDENCY_UNAVAILABLE` |
| GET | `/api/booking/bookings` | JWT | | `200 [booking]`, the caller's bookings, newest first |
| GET | `/api/booking/bookings/{bookingId}` | JWT | | `200` booking · `404 NOT_FOUND` (unknown or someone else's) |
| GET | `/healthz` | | | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | | | `200` when PostgreSQL **and** Redis answer within 2 s, else `503 {"status":"unavailable"}`. RabbitMQ is not checked |
| GET | `/metrics` | | | Prometheus text: see [Metrics](#metrics) |

Booking JSON: `{id, userId, showId, movieId, movieTitle, showStartsAt, seats, seatCount, amountCents, currency, status, paymentId, createdAt, updatedAt}`. Times are RFC 3339 UTC. `paymentId` is `null` until payment-svc has answered. A `FAILED` booking has `seats: []`, because its seat rows are deleted, while `seatCount` keeps the number of seats.

JWT means header `Authorization: Bearer <token>` from user-svc's login. A missing or invalid token gets `401 UNAUTHORIZED`. Tokens are checked locally with the **public** key (RS256, `iss` = `matinee-user-svc`, `exp` required). booking-svc never has the private key. `userId` = `sub`, and the email for the event = the `email` claim.

## Rules

**Seat map**
- The seats come from catalog-svc's layout: rows `A`, `B`, … and numbers `1`…`seatsPerRow`.
- A seat is `BOOKED` if it has a `booking_seats` row, else `HELD` if its Redis key exists, else `AVAILABLE`.
- All Redis keys of a show are read with **one** `MGET`.
- If PostgreSQL or Redis does not answer (down or restarting), the answer is `503 DEPENDENCY_UNAVAILABLE`, as when catalog-svc is down, so the frontend says "try again". The cause is logged with `request_id`.

**Hold**
- Request: 1–6 seats, no duplicates, every seat in the hall, and the show must not have started (`400 VALIDATION_ERROR`). An unknown show gets `404`.
- Any seat that already has a `booking_seats` row → `409 SEAT_TAKEN` with `"seats already booked: C5, …"`, and nothing is written to Redis. A booking can still commit after this check, so `UNIQUE(show_id, seat_id)` at booking time stays the final guard.
- For each seat: `SET seat:{showId}:{seatId} <holdId> NX EX 300`. If any seat is already held, the seats taken by this request are released and the answer is `409 SEAT_TAKEN`, so a hold is all-or-nothing.
- Then `hold:{holdId}` = `{"userId","showId","seats"}` is stored with the same 300 s TTL. Seats are kept in hall order (`A2` before `A10`).

**Release**
- Releasing (DELETE, booking done, booking failed) deletes a seat key **only if it still holds this holdId**. A small Lua script does the compare and the delete as one atomic step in Redis.
- So an old, expired hold can never free a seat that someone else has held since.

**Booking**
1. The hold must exist (else `409 HOLD_EXPIRED`) and belong to the caller (else `404`). All its seat keys must still carry its id (else `409 HOLD_EXPIRED`). `cardNumber` must be 13–19 digits (`400`).
2. The show is fetched from catalog-svc. `amountCents = priceCents × seats`. The price never comes from the client.
3. One transaction writes the booking as `PENDING` plus one `booking_seats` row per seat. `UNIQUE(show_id, seat_id)` is the final guard against double booking: a violation gives `409 SEAT_TAKEN`.
4. `POST /payments` to payment-svc with `idempotencyKey = bookingId` and `X-Request-ID`. Each try has a 2 s timeout. On a timeout, network error or 5xx it **retries once with the same key**, so it can never charge twice. A 4xx is not retried.
5. **APPROVED**: one transaction sets `CONFIRMED` and `payment_id` and inserts the `booking.confirmed` event into `outbox`. Then the hold is released and the answer is `201` with the booking.
6. **DECLINED**: the booking becomes `FAILED` (with the payment id), its `booking_seats` rows are deleted, the hold is released, and the answer is `402 PAYMENT_DECLINED`.
7. **payment-svc still unreachable after the retry**: `FAILED`, seat rows deleted, hold released, `503 DEPENDENCY_UNAVAILABLE`. See [Known limitations](#known-limitations).

Steps 4–7 keep running even if the client disconnects (`context.WithoutCancel`), so a booking is never left `PENDING` because a browser closed. catalog-svc being down gives `503 DEPENDENCY_UNAVAILABLE`. Its GET is also retried once with a 2 s timeout.

**Card number**: it is sent only in the body of the call to payment-svc. It is never stored, never logged and never returned. Request bodies are never logged (a unit test checks the logs).

**Errors**: `{"error":{"code":"...","message":"..."}}`. Unexpected failures give `500 INTERNAL`, with the cause logged with `request_id`.

## Events (transactional outbox, ADR-038)

The confirm transaction writes the event to the `outbox` table, so "booking confirmed" and "event to send" are saved together or not at all. A background loop (the relay) publishes it:
- Every 1 s it takes up to 50 unpublished rows, oldest first, in one transaction with `FOR UPDATE SKIP LOCKED` (ADR-073). With two pods, the other relay skips the rows this one has taken, so each row is sent by one relay.
- It publishes each to exchange `matinee.events` (durable topic, the only object booking-svc declares) with routing key `booking.confirmed`: persistent, `content-type: application/json`, `message-id` = `eventId`.
- It waits for the **publisher confirm** and only then sets `published_at`. At the first failure it stops, commits the rows already sent and tries the rest next round, so the order is kept.
- Every tick the relay also makes sure it has a live connection, even with nothing to send. So the exchange is declared as soon as booking-svc is up (consumers can bind to it), and a dropped connection is noticed early.
- If RabbitMQ is down, bookings keep working and rows wait in the outbox. The relay reconnects with backoff (1 s, 2 s, 4 s … 30 s) and sends them when RabbitMQ is back.
- Delivery is **at-least-once**: a crash between confirm and commit rolls the round back and sends those events again. notification-svc deduplicates by `eventId`.

Event (ARCHITECTURE.md §2.5):
```json
{"eventId":"…","eventType":"booking.confirmed","occurredAt":"2026-12-10T12:00:00Z","bookingId":"…","userId":"…","email":"ana@example.com","movieTitle":"…","showStartsAt":"2026-12-10T18:00:00+06:00","seats":["C5","C6"],"amountCents":80000,"currency":"BDT"}
```
`showStartsAt` is in Asia/Dhaka time (`+06:00`, a fixed offset because Bangladesh has no daylight saving time); `occurredAt` is UTC.

## Data

PostgreSQL database `bookings`, login `booking_svc` (ARCHITECTURE.md §2.5): tables `bookings`, `booking_seats`, `outbox`. The service runs `internal/store/schema.sql` (embedded, idempotent) at every startup. While PostgreSQL is unreachable it retries every 2 s for up to 30 s, then exits. It never creates the database or the login (ADR-035).

Redis: `seat:{showId}:{seatId}` and `hold:{holdId}`, both with a 300 s TTL. There is nothing durable in Redis.

## Metrics

- `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), `go_*`, `process_*`
- `booking_holds_total{result}`: `created` / `seat_taken`
- `bookings_total{status}`: `confirmed` / `declined` / `payment_unavailable` / `seat_taken`
- `booking_outbox_pending`: events not yet confirmed by RabbitMQ (gauge; it grows while RabbitMQ is down)

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |
| `DATABASE_URL` | — (required) | PostgreSQL URL for database `bookings`, login `booking_svc` |
| `REDIS_URL` | — (required) | e.g. `redis://:<password>@redis:6379/0` |
| `RABBITMQ_URL` | — (required) | e.g. `amqp://<user>:<password>@rabbitmq:5672/` |
| `CATALOG_URL` | — (required) | catalog-svc base URL, `http://catalog-svc:8080` |
| `PAYMENT_URL` | — (required) | payment-svc base URL, `http://payment-svc:8080` |
| `JWT_PUBLIC_KEY_FILE` | — (required) | user-svc's PEM RSA **public** key |
| `TEST_DATABASE_URL` | — | Tests only: enables the PostgreSQL integration tests |
| `TEST_REDIS_URL` | — | Tests only: enables the Redis integration tests |

The service stops at startup (exit 1) if a required variable is unset, the key file is missing or invalid, or the schema can't be created within 30 s. URLs are never logged. `.env.example` lists sample values; nothing loads it automatically.

## Known limitations

- **Payment may have succeeded although the booking failed (503).** If payment-svc approved the payment but both answers were lost (timeout, then the retry also failed), the booking is `FAILED` and the customer sees `503`. payment-svc has stored that payment under `idempotencyKey = bookingId`, so it can be found (`payments.booking_id`) and refunded by hand. booking-svc logs `payment may have succeeded` with the `booking_id`. A reconciliation job is out of scope.
- **Events need a bound queue.** The exchange drops a message that no queue is bound to, even though the publish is confirmed. With docker compose (and later Kubernetes) the queue is created from `deploy/platform/rabbitmq/definitions.json` before booking-svc starts (ADR-043). Only a bare RabbitMQ container, as in the walkthrough below, still depends on notification-svc having run once.
- **At-least-once events:** consumers must deduplicate by `eventId`.
- **Hold vs. seat key expiry:** both expire after 300 s. A booking checks that every seat key still carries the hold's id, and `UNIQUE(show_id, seat_id)` is the final guard.

## Layout

```
main.go                          config, logger, pool + schema, Redis, clients, outbox relay, server, graceful shutdown (SIGTERM/SIGINT, max 20 s)
healthcheck.go                  `healthcheck` subcommand for Docker's HEALTHCHECK (GET /readyz); healthcheck_test.go tests it
Dockerfile, .dockerignore       image build (see Container)
internal/auth/token.go           RS256 verification with the public key only
internal/store/store.go          PostgreSQL: bookings, seats, outbox (pgxpool)
internal/store/schema.sql        tables and indexes, embedded into the binary
internal/holds/holds.go          Redis holds: SET NX EX, Lua compare-and-delete, MGET
internal/catalog/client.go       GET /api/catalog/shows/{id} (2 s timeout, 1 retry)
internal/payment/client.go       POST /payments (2 s timeout, 1 retry with the same idempotency key)
internal/events/publisher.go     RabbitMQ: exchange declare, persistent publish, publisher confirms, reconnect
internal/outbox/relay.go         background loop: outbox rows → RabbitMQ, booking_outbox_pending
internal/server/server.go        routes, dependency interfaces, /healthz, /readyz, business metrics
internal/server/holds.go         seat map, create/delete hold
internal/server/bookings.go      booking flow, list, get, event JSON
internal/server/helpers.go       bearer token, JSON body, seat layout, card format
internal/server/middleware.go    request ID, log line, HTTP metrics
internal/server/*_test.go        unit tests with in-memory fakes (no infrastructure)
internal/*/…integration_test.go  Redis / PostgreSQL tests, skipped unless TEST_* is set
```

## Run locally with the other services (PowerShell)

booking-svc needs user-svc (for a token and the public key), catalog-svc (shows) and payment-svc, each with its own data store, plus Redis and RabbitMQ. Docker Desktop must be running. Each service runs from source on its own port:

| Service | Port | Data store container (host port) |
|---|---|---|
| user-svc | 8081 | `matinee-users-pg` (5432) |
| catalog-svc | 8082 | `matinee-catalog-mongo` (27017) |
| payment-svc | 8083 | `matinee-payments-pg` (5433) |
| booking-svc | 8084 | `matinee-bookings-pg` (5434), `matinee-redis` (6379), `matinee-rabbitmq` (5672, UI 15672) |

**1. The other three services.** Follow their READMEs (keys, containers, environment). Set `$env:PORT` before starting each one: `8081` for user-svc, `8082` for catalog-svc (run `npm run build` and `npm run seed` first, so today's shows exist), `8083` for payment-svc. Each one runs in its own PowerShell window.

**2. booking-svc's containers** (new window, from `services/booking-svc`). The passwords are random and live only in this window:
```powershell
$env:BOOKING_SVC_DB_PASSWORD = [guid]::NewGuid().ToString("N")
$env:REDIS_PASSWORD = [guid]::NewGuid().ToString("N")
$env:RABBITMQ_PASSWORD = [guid]::NewGuid().ToString("N")
docker run -d --name matinee-bookings-pg -e POSTGRES_DB=bookings -e POSTGRES_USER=booking_svc -e POSTGRES_PASSWORD=$env:BOOKING_SVC_DB_PASSWORD -p 5434:5432 postgres:18.7-alpine3.24
docker run -d --name matinee-redis -p 6379:6379 redis:8.12.0-alpine3.23 redis-server --requirepass $env:REDIS_PASSWORD
docker run -d --name matinee-rabbitmq -e RABBITMQ_DEFAULT_USER=matinee -e RABBITMQ_DEFAULT_PASS=$env:RABBITMQ_PASSWORD -p 5672:5672 -p 15672:15672 rabbitmq:4.4.1-management-alpine
```
Remove them when done: `docker rm -f matinee-bookings-pg matinee-redis matinee-rabbitmq`.

**3. Environment and start** (same window):
```powershell
$env:PORT = "8084"
$env:DATABASE_URL = "postgres://booking_svc:$($env:BOOKING_SVC_DB_PASSWORD)@localhost:5434/bookings?sslmode=disable"
$env:REDIS_URL = "redis://:$($env:REDIS_PASSWORD)@localhost:6379/0"
$env:RABBITMQ_URL = "amqp://matinee:$($env:RABBITMQ_PASSWORD)@localhost:5672/"
$env:CATALOG_URL = "http://localhost:8082"
$env:PAYMENT_URL = "http://localhost:8083"
$env:JWT_PUBLIC_KEY_FILE = "..\user-svc\keys\jwt-public.pem"
go run .
```
You should see `database schema ready`, then `server starting`. RabbitMQ needs ~10 s to start. Until then the relay logs `outbox publish failed, will retry`, which is harmless.

**4. Walkthrough** (another window). Windows PowerShell 5.1 throws on 4xx/5xx, so `Call` prints the status and body in both cases:
```powershell
function Call($method, $url, $body, $token) {
  $headers = @{}; if ($token) { $headers.Authorization = "Bearer $token" }
  $json = if ($body) { $body | ConvertTo-Json } else { $null }
  try {
    $r = Invoke-WebRequest -UseBasicParsing -Method $method $url -Headers $headers -ContentType application/json -Body $json
    "$($r.StatusCode) $($r.Content)"
  } catch { "$([int]$_.Exception.Response.StatusCode) $($_.ErrorDetails.Message)" }
}
$B = "http://localhost:8084/api/booking"
```
Log in through user-svc:
```powershell
Call Post http://localhost:8081/api/users/register @{ email = "ana@example.com"; password = "s3cret-pass"; name = "Ana" }   # 201 (409 EMAIL_TAKEN on a second run is fine)
$token = (Invoke-RestMethod -Method Post http://localhost:8081/api/users/login -ContentType application/json -Body (@{ email = "ana@example.com"; password = "s3cret-pass" } | ConvertTo-Json)).token
```
Pick a show that hasn't started yet (today's in Dhaka) and look at its seat map (public):
```powershell
$today = [DateTime]::UtcNow.AddHours(6).ToString("yyyy-MM-dd")
$tomorrow = [DateTime]::UtcNow.AddHours(30).ToString("yyyy-MM-dd")
$show = (Invoke-RestMethod "http://localhost:8082/api/catalog/shows?date=$tomorrow")[0]
$show | Select-Object id, movieTitle, startsAt, priceCents
$map = Invoke-RestMethod "$B/shows/$($show.id)/seats"
$map.seats | Group-Object state | Select-Object Name, Count      # all AVAILABLE
```
Before booking, the event needs a queue to go to. **Now that notification-svc exists, start it instead** (services/notification-svc/README.md, "Run with booking-svc"): it creates `notification.booking-confirmed` as a quorum queue with a DLQ. The manual binding below creates a *classic* queue, which then blocks notification-svc (`PRECONDITION_FAILED`) until it is deleted; use it only to look at raw events without notification-svc (`%2F` is the default vhost `/`):
```powershell
$mq = @{ Authorization = "Basic " + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("matinee:$($env:RABBITMQ_PASSWORD)")) }
Invoke-RestMethod -Method Put http://localhost:15672/api/queues/%2F/notification.booking-confirmed -Headers $mq -ContentType application/json -Body '{"durable":true}'
Invoke-RestMethod -Method Post http://localhost:15672/api/bindings/%2F/e/matinee.events/q/notification.booking-confirmed -Headers $mq -ContentType application/json -Body '{"routing_key":"booking.confirmed"}'
```
(`$env:RABBITMQ_PASSWORD` is in the window from step 2. Copy it over, or run this there.)

Hold two seats, see them as `HELD`, and book with an approved card (`201 CONFIRMED`):
```powershell
$hold = (Call Post "$B/holds" @{ showId = $show.id; seats = @("C5", "C6") } $token)
$hold                                                                    # 201 {"holdId":…,"expiresAt":…}
$holdId = ($hold.Substring(4) | ConvertFrom-Json).holdId
(Invoke-RestMethod "$B/shows/$($show.id)/seats").seats | Where-Object state -ne AVAILABLE
Call Post "$B/bookings" @{ holdId = $holdId; cardNumber = "4111111111111111" } $token   # 201 … "status":"CONFIRMED"
(Invoke-RestMethod "$B/shows/$($show.id)/seats").seats | Where-Object state -ne AVAILABLE   # C5, C6 BOOKED
```
Book with the decline test card (`402 PAYMENT_DECLINED`; the seat is free again):
```powershell
$holdId = ((Call Post "$B/holds" @{ showId = $show.id; seats = @("D1") } $token).Substring(4) | ConvertFrom-Json).holdId
Call Post "$B/bookings" @{ holdId = $holdId; cardNumber = "4000000000000002" } $token    # 402
(Invoke-RestMethod "$B/shows/$($show.id)/seats").seats | Where-Object id -eq D1         # AVAILABLE
```
Hold the same seat twice (`201`, then `409 SEAT_TAKEN`), then release it:
```powershell
$first = Call Post "$B/holds" @{ showId = $show.id; seats = @("E1") } $token; $first
Call Post "$B/holds" @{ showId = $show.id; seats = @("E1", "E2") } $token                # 409 SEAT_TAKEN (E2 not held either)
Call Delete "$B/holds/$(($first.Substring(4) | ConvertFrom-Json).holdId)" $null $token  # 204
Call Post "$B/holds" @{ showId = $show.id; seats = @("C5", "C7") } $token                # 409 SEAT_TAKEN "seats already booked: C5" (C7 not held)
```
My bookings (newest first: the `FAILED` one, then the `CONFIRMED` one) and validation:
```powershell
Call Get "$B/bookings" $null $token
Call Post "$B/holds" @{ showId = $show.id; seats = @("Z99") } $token                    # 400
Call Post "$B/holds" @{ showId = $show.id; seats = @("A1") } $null                      # 401
```
**See the event**: open http://localhost:15672 (user `matinee`, the password from step 2) → *Queues and Streams* → `notification.booking-confirmed` → *Get messages*. The payload is the `booking.confirmed` JSON with `showStartsAt` in `+06:00`. Or from PowerShell:
```powershell
$msgs = Invoke-RestMethod -Method Post http://localhost:15672/api/queues/%2F/notification.booking-confirmed/get -Headers $mq -ContentType application/json -Body '{"count":5,"ackmode":"ack_requeue_true","encoding":"auto"}'
$msgs.payload
```
Outbox and metrics:
```powershell
docker exec matinee-bookings-pg psql -U booking_svc -d bookings -c "SELECT id, routing_key, published_at FROM outbox"
(Invoke-WebRequest -UseBasicParsing http://localhost:8084/metrics).Content -split "`n" | Select-String '^booking'
```
RabbitMQ down does not stop bookings: run `docker stop matinee-rabbitmq`, book another seat (`201`), and `booking_outbox_pending` becomes `1`. Then run `docker start matinee-rabbitmq`: within ~30 s the relay sends the event and the gauge returns to `0`. Redis down makes `/readyz` return `503`.

Stop with **Ctrl+C**: `shutting down`, then `stopped`.

## Test and lint

Unit tests (no infrastructure; the integration tests show as skipped):
```powershell
go test ./...
```
Integration tests, against the containers from step 2 (same window):
```powershell
$env:TEST_DATABASE_URL = "postgres://booking_svc:$($env:BOOKING_SVC_DB_PASSWORD)@localhost:5434/bookings?sslmode=disable"
$env:TEST_REDIS_URL = "redis://:$($env:REDIS_PASSWORD)@localhost:6379/0"
go test -count=1 -v -run Integration ./...
```
- **Redis:** 20 goroutines hold the same seat at once and exactly one wins. Releasing with a stale hold id leaves the other hold's seat alone.
- **PostgreSQL:** a second booking of the same seat is stopped by `UNIQUE(show_id, seat_id)`, and nothing of it is left behind. Confirming writes the outbox row with the exact payload text, and the relay marks it published. Two relays at once: while the first holds its batch, the second sends none of those rows, and each is sent once (ADR-073). The outbox tests also mark any other waiting rows of the test database as published.
- **Both** (needs both variables): a seat booked in PostgreSQL cannot be held through the HTTP handler (`409 SEAT_TAKEN`), and no seat key is written to Redis.
- The tests clean up their rows and keys.

Lint:
```powershell
gofmt -l .; go vet ./...
```
`gofmt -l .` must print nothing.

## Container

Same image layout as user-svc: `golang:1.27.5-alpine3.24` build, `gcr.io/distroless/static:nonroot` (digest-pinned) runtime, uid 65532, read-only root FS, `HEALTHCHECK` = `/app healthcheck` (GETs its own `/readyz`, i.e. PostgreSQL + Redis; `healthcheck.go`, ADR-043).

In docker compose (README.md "Run locally") it gets only the public key (`/run/secrets/jwt_public_key`) and starts after PostgreSQL, Redis, catalog-svc and payment-svc are healthy and `rabbitmq-init` has created the queues, so the first event already has a queue.
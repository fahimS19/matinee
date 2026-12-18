# notification-svc

Background worker: consumes `booking.confirmed` from RabbitMQ and sends the e-ticket: an email through SMTP in DEV (Mailpit), a structured log line in PROD. It has no business API. Python 3.14, `pika` (`BlockingConnection`).

## How it works

```
booking-svc ──outbox relay──▶ matinee.events (topic) ──booking.confirmed──▶ notification.booking-confirmed (quorum)
                                                                              │  prefetch 1, manual ack
                                                                              ▼
                                                                      notification-svc ──▶ SMTP (Mailpit) / log line
                                                                              │ reject, or returned > 5 times
                                                                              ▼
                                               matinee.dlx (topic) ──▶ notification.booking-confirmed.dlq
```

At startup (and after every reconnect) the service declares, idempotently:

| Object | Settings |
|---|---|
| Exchange `matinee.events` | durable topic (same arguments as booking-svc) |
| Exchange `matinee.dlx` | durable topic; dead-lettered messages keep routing key `booking.confirmed` |
| Queue `notification.booking-confirmed.dlq` | durable, bound to `matinee.dlx` with `booking.confirmed` |
| Queue `notification.booking-confirmed` | **quorum**, `x-dead-letter-exchange: matinee.dlx`, `x-delivery-limit: 5`, bound to `matinee.events` with `booking.confirmed` |

Per message (prefetch 1, so one at a time):

| Case | Answer to RabbitMQ | `notifications_total{result}` |
|---|---|---|
| Valid event, e-ticket sent | `basic.ack` | `sent` |
| `eventId` already handled | `basic.ack`, nothing sent | `duplicate` |
| Not JSON, not an object, a field missing/empty/wrong type, `eventType` ≠ `booking.confirmed` | `basic.reject`, `requeue=false` → straight to the DLQ | `rejected` |
| Sending failed (SMTP down, refused, timeout) | wait 2 s, then `basic.reject`, `requeue=true` → after 5 returns RabbitMQ moves it to the DLQ (6 attempts in total) | `failed` (once per attempt) |

- **Why `reject` and not `nack` for a retry:** since RabbitMQ 4.3, a `basic.nack` with requeue does *not* count towards `x-delivery-limit`, so a message that can never be sent would loop forever. `basic.reject` with requeue does count. The integration test proves the 6 attempts (ADR-040).
- **Deduplication:** the last 10 000 handled `eventId`s are kept in memory. A restart forgets them, so an event RabbitMQ redelivers after a restart (e.g. the pod stopped between sending and acking) is emailed once more. Delivery is at-least-once anyway (ADR-038), so this is accepted. An `eventId` is remembered only after a successful send, so a failed send is retried.
- **Email address:** never logged in full: `fahim@gmail.com` → `f***@gmail.com`, also inside SMTP error texts.
- **Show time:** converted to Asia/Dhaka (UTC+06:00, fixed offset, the same definition catalog-svc uses; no time-zone database needed).
- **Reconnect:** if RabbitMQ is down or the connection drops, it waits 1 s, 2 s, 4 s … up to 30 s and connects again. `/readyz` is `200` only while connected and consuming.
- **Shutdown:** on SIGTERM/SIGINT it stops consuming, finishes the current message (including the 2 s retry wait), closes the connection and exits; ≤ 1 s poll + ≤ 10 s SMTP timeout + 2 s, within the 20 s budget.

E-ticket email (plain text, from `NOTIFY_FROM`):
```
Subject: Your Matinee e-ticket: The Lantern Keeper

Thank you for booking with Matinee.

Movie:    The Lantern Keeper
Show:     Thu 03 Dec 2026, 10:00 (Asia/Dhaka)
Seats:    A1
Amount:   BDT 400.00
Booking:  25338edf-a5e7-4f4a-875f-b39768facf17

Show this email at the entrance.
```
With `SMTP_HOST` unset (PROD) the same data is one log line: `"msg": "e-ticket (log delivery)"` with `booking_id`, `to` (masked), `movie_title`, `show_starts_at`, `seats`, `amount`.

## Why it has an HTTP server

Kubernetes checks the worker with probes and Prometheus scrapes its metrics, both over HTTP. The consumer blocks the main thread, so Python's built-in `http.server` runs in a background thread and answers only the three paths below. No web framework is needed.

## Endpoints

| Method | Path | Response |
|---|---|---|
| GET | `/healthz` | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | `200 {"status":"ok"}` while connected to RabbitMQ and consuming; otherwise `503 {"error":{"code":"NOT_READY",…}}` |
| GET | `/metrics` | Prometheus text: `notifications_total{result="sent\|duplicate\|rejected\|failed"}`, `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), plus `process_*` on Linux |

Any other path returns `404` with the §2.2 error body. Every response carries `X-Request-ID`. Each request writes one JSON log line to stdout.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port of the health/metrics server |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |
| `RABBITMQ_URL` | — (required) | e.g. `amqp://<user>:<password>@rabbitmq:5672/` |
| `SMTP_HOST` | unset | Set → email through SMTP (no login, no TLS: Mailpit). Unset → log line (PROD) |
| `SMTP_PORT` | `1025` | SMTP port (Mailpit's) |
| `NOTIFY_FROM` | `tickets@matinee.local` | `From` address of the e-ticket |

`.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Known issues

- **Events published before the queue exists are lost** on a bare RabbitMQ (the exchange drops a message no queue is bound to). Fixed in docker compose: `rabbitmq-init` imports `deploy/platform/rabbitmq/definitions.json` (the same topology as the table above, identical queue arguments) before booking-svc and notification-svc start (ADR-043). Verified: with notification-svc stopped, a booking's event waited in the queue and was emailed after the start. Phase 2 reuses the file.
- **One duplicate email after a restart is possible** (in-memory dedupe, see above).
- **pika 1.5.0 marks `BlockingConnection` as deprecated** (removal planned for pika 2.0, which is not released). It works and is pinned; the tests show the `DeprecationWarning`. See BUILD_PLAN.md open items.
- **An old classic queue blocks startup.** If `notification.booking-confirmed` was created by hand as a classic queue (the old booking-svc walkthrough did this), the quorum declaration fails with `PRECONDITION_FAILED` and the service keeps logging `rabbitmq unavailable, will reconnect`. Delete that queue once (RabbitMQ UI → Queues → delete, or the `Invoke-RestMethod -Method Delete` line in the walkthrough).

## Layout

```
src/notification_svc/__main__.py  entry point: config, signals, HTTP thread, consumer, shutdown
src/notification_svc/consumer.py  pika: topology, consume loop, reconnect backoff, ack/reject (handle_delivery)
src/notification_svc/handler.py   one message → Outcome (ACK / REJECT / RETRY); in-memory dedupe (SeenEvents)
src/notification_svc/event.py     booking.confirmed validation → BookingConfirmed
src/notification_svc/sender.py    SmtpSender (smtplib), LogSender, build_sender(env)
src/notification_svc/ticket.py    e-ticket text, Asia/Dhaka time, amount, email masking
src/notification_svc/health.py    HealthServer + handler for /healthz, /readyz, /metrics
src/notification_svc/logs.py      JSON log formatter
src/notification_svc/metrics.py   Prometheus registry and counters
tests/test_handler.py             unit tests with fakes (no RabbitMQ, no SMTP)
tests/test_health.py              /healthz, /readyz
tests/test_integration.py         real RabbitMQ, skipped unless TEST_RABBITMQ_URL is set
pyproject.toml                    dependencies (pinned), pytest and ruff settings
```

## Setup, test, lint (PowerShell, from `services/notification-svc`)

One-time setup:
```powershell
py -3.14 -m venv .venv
```
```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```
Unit tests (the integration tests show as skipped):
```powershell
.\.venv\Scripts\python.exe -m pytest
```
Integration tests against the RabbitMQ container from the booking-svc README (`$env:RABBITMQ_PASSWORD` from that window). They use the real queue names and **purge both queues first**, so stop notification-svc and don't run them when you need the queued messages:
```powershell
$env:TEST_RABBITMQ_URL = "amqp://matinee:$($env:RABBITMQ_PASSWORD)@localhost:5672/"
.\.venv\Scripts\python.exe -m pytest -v tests/test_integration.py
```
- A published event is consumed, handed to the (fake) sender once and acked.
- A poison message (not JSON) lands in the DLQ with `x-death` reason `rejected`; the sender is never called.
- A send that always fails is tried 6 times, then lands in the DLQ with reason `delivery_limit`.

Lint:
```powershell
.\.venv\Scripts\ruff.exe check .; .\.venv\Scripts\ruff.exe format --check .
```

## Run with booking-svc (PowerShell)

Ports (docs/WORKFLOW.md): user-svc 8081, catalog-svc 8082, payment-svc 8083, booking-svc 8084, **notification-svc 8085**, Mailpit SMTP 1025 and UI 8025.

**1. The other services.** Start user-, catalog-, payment- and booking-svc with their containers as in the booking-svc README ("Run locally with the other services"), but **skip its step that binds the queue by hand**: notification-svc creates the queue. If you did bind it earlier, delete the old classic queue once (in the booking-svc window, where `$mq` and `$env:RABBITMQ_PASSWORD` exist):
```powershell
Invoke-RestMethod -Method Delete http://localhost:15672/api/queues/%2F/notification.booking-confirmed -Headers $mq
```

**2. Mailpit** (a fake SMTP server with a web UI; mail lives in memory only):
```powershell
docker run -d --name matinee-mailpit -p 1025:1025 -p 8025:8025 axllent/mailpit:v1.34.1
```
Remove it when done: `docker rm -f matinee-mailpit`.

**3. Start notification-svc** (new window, from `services/notification-svc`; copy `$env:RABBITMQ_PASSWORD` from the booking-svc window):
```powershell
$env:PORT = "8085"
$env:RABBITMQ_URL = "amqp://matinee:$($env:RABBITMQ_PASSWORD)@localhost:5672/"
$env:SMTP_HOST = "localhost"
$env:SMTP_PORT = "1025"
.\.venv\Scripts\python.exe -m notification_svc
```
You should see `server starting` (`"delivery": "smtp"`), then `consuming`. Check it:
```powershell
Invoke-RestMethod http://localhost:8085/readyz
```
Stop with **Ctrl+C**: `shutting down`, then `stopped`.

**4. Walkthrough** (another window). Define `Call`, `$B` and `$token` and pick `$show` exactly as in the booking-svc README walkthrough, then this helper books the first free seat with an approved card. `$mq` is the RabbitMQ UI login header from the booking-svc README:
```powershell
function Book {
  $seat = ((Invoke-RestMethod "$B/shows/$($show.id)/seats").seats | Where-Object state -eq AVAILABLE | Select-Object -First 1).id
  $holdId = ((Call Post "$B/holds" @{ showId = $show.id; seats = @($seat) } $token).Substring(4) | ConvertFrom-Json).holdId
  Call Post "$B/bookings" @{ holdId = $holdId; cardNumber = "4111111111111111" } $token
}
function Queues { (Invoke-RestMethod http://localhost:15672/api/queues/%2F -Headers $mq) | Where-Object name -like 'notification*' | Select-Object name, messages }
```

*4a. Book → e-ticket in Mailpit.*
```powershell
Book                                                    # 201 … "status":"CONFIRMED"
```
Open http://localhost:8025: the e-ticket to `ana@example.com` is there, with the Dhaka show time, the seat, the amount in BDT and the booking id. The notification-svc window logs `e-ticket sent` with `"to": "a***@example.com"`.

*4b. Consumer down → messages wait.* Press **Ctrl+C** in the notification-svc window, then:
```powershell
Book; Book
Start-Sleep 8                                           # relay ~1 s + RabbitMQ UI stats refresh ~5 s
Queues                                                  # notification.booking-confirmed  2
```
(Or http://localhost:15672 → *Queues and Streams*: 2 messages ready.) Start notification-svc again (step 3): it logs two `e-ticket sent` lines, Mailpit shows both emails, and `Queues` returns to 0.

*4c. SMTP down → retries → DLQ.*
```powershell
docker stop matinee-mailpit
Book
```
The notification-svc window logs `e-ticket send failed, will retry` 6 times, about 6 s apart (2 s wait + ~4 s for Windows to give up connecting to `localhost`). After ~40 s:
```powershell
Queues                                                  # .dlq  1, main queue 0
(Invoke-WebRequest -UseBasicParsing http://localhost:8085/metrics).Content -split "`n" | Select-String '^notifications_total'   # failed 6
docker start matinee-mailpit
```
In the RabbitMQ UI, `notification.booking-confirmed.dlq` → *Get messages* shows the event with header `x-death` → `reason: delivery_limit`. Nothing moves messages back from the DLQ automatically; that is a manual decision (RabbitMQ UI *Move messages* with the shovel plugin, or re-publish).

*Optional: RabbitMQ down.* `docker stop matinee-rabbitmq` → `/readyz` returns `503 NOT_READY` and the log shows `rabbitmq unavailable, will reconnect` with growing waits; `docker start matinee-rabbitmq` → `consuming` again, `/readyz` `200`.

## Container

`Dockerfile`: same layout as payment-svc (`python:3.14.11-slim-trixie`, no pip at runtime, venv from `constraints.txt` (ADR-042), uid 10001, read-only root FS, `python -m notification_svc`). `HEALTHCHECK`: Python's `urllib` on `/readyz`, so the container is healthy only while it consumes.

In docker compose: `SMTP_HOST=mailpit`, `SMTP_PORT=1025`. It starts after `rabbitmq-init` has imported the topology, so its own declaration finds identical objects (a no-op). No published port.
# payment-svc

Mock payment service: approves every card except `4000000000000002`, idempotent by key (ADR-009). Internal only; booking-svc is its only caller, so there is no JWT. Python 3.14 + FastAPI, served by uvicorn; PostgreSQL through `psycopg` 3 and `psycopg_pool`.

## Endpoints

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/payments` | `{idempotencyKey, bookingId, userId, amountCents, currency, cardNumber}` | `201 {paymentId, status}` new key · `200` same result for a repeat · `400 VALIDATION_ERROR` · `409 IDEMPOTENCY_CONFLICT` |
| GET | `/payments/{paymentId}` | | `200 {paymentId, bookingId, userId, amountCents, currency, cardLast4, status, createdAt}` · `404 NOT_FOUND` |
| GET | `/healthz` | | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | | `200 {"status":"ok"}` when PostgreSQL answers within 2 s, else `503 {"status":"unavailable"}` |
| GET | `/metrics` | | Prometheus text: `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), plus `process_*` on Linux |

Rules:
- Mock decision: `status` is `DECLINED` for card `4000000000000002`, `APPROVED` for every other valid card. A decline is a normal `201`, not an error.
- Validation (`400 VALIDATION_ERROR`): `idempotencyKey`, `bookingId`, `userId` 1–100 characters after trimming; `amountCents` an integer > 0 (not `"100"`, not `1.5`); `currency` exactly `BDT`; `cardNumber` a string of 13–19 digits (no spaces or dashes). The message names the field, never its value.
- Idempotency: the first request with a key → `201`. Same key and same body → `200` with the same `paymentId` and `status`, no new row. Same key, different body → `409 IDEMPOTENCY_CONFLICT`. "Same body" compares `bookingId`, `userId`, `amountCents`, `currency` and the card's **last 4 digits** (the full number is not stored, so a different card with the same last 4 counts as the same request).
- Concurrency: the insert is `INSERT … ON CONFLICT (idempotency_key) DO NOTHING RETURNING`; if no row comes back, the existing row is read. The `UNIQUE` constraint decides, so two identical requests at the same moment still create one row (proved by the integration test).
- Card data: only the last 4 digits are stored and returned (`cardLast4`). The full number is never stored, returned or logged.
- Errors: `{"error":{"code":"...","message":"..."}}`. Unknown paths → `404 NOT_FOUND`, wrong method → `405 METHOD_NOT_ALLOWED`, unexpected failures → `500 INTERNAL` (cause logged with `request_id`).

Every response carries `X-Request-ID` (the caller's value, or a new UUID). Each request writes one JSON log line to stdout; payment events (`payment created`, `payment replayed`, `idempotency conflict`) add `payment_id`, `status` and `card_last4`. Request bodies and `DATABASE_URL` are never logged. FastAPI's `/docs` pages are switched off.

## Database

Table `payments` in database `payments`, login `payment_svc` (ARCHITECTURE.md §2.5). The service runs `src/payment_svc/schema.sql` (shipped in the package, `CREATE TABLE IF NOT EXISTS`) at every startup, retrying every 2 s for up to 30 s while PostgreSQL is unreachable, then exits. It never creates the database or the login: the platform does (ADR-035).

The pool checks each connection before handing it out, so after a PostgreSQL restart broken connections are replaced instead of failing the next request.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |
| `DATABASE_URL` | — (required) | PostgreSQL URL for database `payments`, login `payment_svc` |
| `TEST_DATABASE_URL` | — | Tests only: enables the integration test |

The service stops at startup (exit 1) if `DATABASE_URL` is unset or the schema cannot be created within 30 s. `.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Layout

```
src/payment_svc/__main__.py    entry point: config, logging, pool + schema (with retry), uvicorn with graceful shutdown (SIGTERM/SIGINT, max 20 s)
src/payment_svc/app.py         create_app(repo): middleware (request ID, log line, metrics, 500), error handlers, routes
src/payment_svc/payments.py    Pydantic request/response models, mock decision, "same request" check
src/payment_svc/repository.py  PaymentRepository interface + PostgresRepository (psycopg_pool)
src/payment_svc/schema.sql     the payments table
src/payment_svc/logs.py        JSON log formatter
src/payment_svc/metrics.py     Prometheus registry, counter and histogram
tests/conftest.py              FakeRepository (in memory) and the test client
tests/test_health.py, tests/test_payments.py   unit tests, no database needed
tests/test_integration_postgres.py             concurrency test against a real PostgreSQL
pyproject.toml                 dependencies (pinned), pytest and ruff settings
```

## Run locally (PowerShell, from `services/payment-svc`)

**1. One-time setup**: a virtual environment with the service and its dev tools installed:
```powershell
py -3.14 -m venv .venv
```
```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

**2. Temporary PostgreSQL** (Docker Desktop running). Port **5433** on the host, so it doesn't clash with user-svc's container on 5432. The password is random and lives only in this PowerShell session.
```powershell
$env:PAYMENT_SVC_DB_PASSWORD = [guid]::NewGuid().ToString("N")
docker run -d --name matinee-payments-pg -e POSTGRES_DB=payments -e POSTGRES_USER=payment_svc -e POSTGRES_PASSWORD=$env:PAYMENT_SVC_DB_PASSWORD -p 5433:5432 postgres:18.7-alpine3.24
```
Remove it when done: `docker rm -f matinee-payments-pg`.

**3. Environment and start** (same PowerShell window):
```powershell
$env:DATABASE_URL = "postgresql://payment_svc:$($env:PAYMENT_SVC_DB_PASSWORD)@localhost:5433/payments"
.\.venv\Scripts\python.exe -m payment_svc
```
You should see `database schema ready`, then `server starting`. Another port: `$env:PORT = "8081"` before starting.

**4. Try it** (in a second window). Windows PowerShell 5.1 throws on 4xx/5xx, so `Send-Payment` prints the status and the body in both cases:
```powershell
function Send-Payment($body) {
  try {
    $r = Invoke-WebRequest -UseBasicParsing -Method Post http://localhost:8080/payments -ContentType application/json -Body ($body | ConvertTo-Json)
    "$($r.StatusCode) $($r.Content)"
  } catch { "$([int]$_.Exception.Response.StatusCode) $($_.ErrorDetails.Message)" }
}
$pay = @{ idempotencyKey = "booking-1"; bookingId = "booking-1"; userId = "user-1"; amountCents = 80000; currency = "BDT"; cardNumber = "4111111111111111" }
```
Approve (`201 APPROVED`):
```powershell
Send-Payment $pay
```
Replay: same key, same body (`200`, same `paymentId`, no new row):
```powershell
Send-Payment $pay
```
Conflict: same key, different amount (`409 IDEMPOTENCY_CONFLICT`):
```powershell
$conflict = $pay.Clone(); $conflict.amountCents = 1
Send-Payment $conflict
```
Decline with the test card (`201 DECLINED`):
```powershell
$decline = $pay.Clone(); $decline.idempotencyKey = "booking-2"; $decline.bookingId = "booking-2"; $decline.cardNumber = "4000000000000002"
Send-Payment $decline
```
Validation (`400 VALIDATION_ERROR`):
```powershell
$bad = $pay.Clone(); $bad.idempotencyKey = "booking-3"; $bad.currency = "USD"
Send-Payment $bad
```
Read a payment back (only `cardLast4`), and an unknown id (`404`):
```powershell
$id = (Invoke-RestMethod -Method Post http://localhost:8080/payments -ContentType application/json -Body ($pay | ConvertTo-Json)).paymentId
Invoke-RestMethod http://localhost:8080/payments/$id
try { Invoke-RestMethod http://localhost:8080/payments/00000000-0000-0000-0000-000000000000 } catch { $_.Exception.Response.StatusCode.value__ }   # 404
```
Check what is stored (last 4 digits only):
```powershell
docker exec matinee-payments-pg psql -U payment_svc -d payments -c "SELECT idempotency_key, card_last4, status FROM payments"
```
Readiness follows the database:
```powershell
docker stop matinee-payments-pg
try { Invoke-RestMethod http://localhost:8080/readyz } catch { $_.Exception.Response.StatusCode.value__ }   # 503
docker start matinee-payments-pg
Invoke-RestMethod http://localhost:8080/readyz   # ok again after a few seconds
```

Stop the service with **Ctrl+C**.

## Test and lint

Unit tests (no database; the integration test shows as skipped):
```powershell
.\.venv\Scripts\python.exe -m pytest
```
Integration test (needs the temporary PostgreSQL from step 2, same window):
```powershell
$env:TEST_DATABASE_URL = "postgresql://payment_svc:$($env:PAYMENT_SVC_DB_PASSWORD)@localhost:5433/payments"
.\.venv\Scripts\python.exe -m pytest -v tests/test_integration_postgres.py
```
It sends two identical `POST /payments` from two threads at the same moment and checks: one `201`, one `200`, same `paymentId`, exactly one row. It deletes its row afterwards.

Lint:
```powershell
.\.venv\Scripts\ruff.exe check .; .\.venv\Scripts\ruff.exe format --check .
```
`ruff format .` (without `--check`) fixes formatting.

## Container

`Dockerfile`: the build stage (`python:3.14.11-slim-trixie`) creates `/opt/venv` and runs `pip install -c constraints.txt .`. That is not editable, so `schema.sql` and compiled `.pyc` files are in the venv. `constraints.txt` pins every runtime dependency, transitive ones too (ADR-042); its header has the command to regenerate it after a `pyproject.toml` change. The runtime has only the venv (pip removed from it and from the system Python, ADR-066), uid 10001, `PYTHONDONTWRITEBYTECODE=1`, a read-only root FS, and `python -m payment_svc`. `HEALTHCHECK`: Python's `urllib` on `/readyz`.

In docker compose it has no published port and no gateway route; only booking-svc calls it (`http://payment-svc:8080`).
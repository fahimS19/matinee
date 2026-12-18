# data-generator

A command-line job that acts like a few customers: it registers users, browses movies and shows, picks seats, holds them, and then pays, gets declined, or walks away. It runs once and exits; in Kubernetes it will be a CronJob. Python 3.14, **standard library only** (HTTP with `urllib.request`).

## Why (ADR-026)

Matinee has no real customers, but the daily data export and the Databricks report (ARCHITECTURE.md §8) need bookings every day, and the SLOs and alerts need steady end-to-end traffic. The generator goes through the **public API only**, the same calls the frontend makes, and never touches a database. So its data is realistic and it exercises the gateway, every business service, RabbitMQ and the e-ticket.

Every request carries `User-Agent: matinee-data-generator/<version>` (now `0.1.0`), so its traffic can be told apart in metrics and logs, plus a fresh `X-Request-ID`.

## What one run does

1. **Users.** Registers `NEW_USERS` users with emails like `gen-3f9a1c2b7d10@example.com` and a random password (Python's `secrets`), then logs each one in. Passwords live only in memory: they are never logged, printed or written anywhere. A user that can't be created is skipped. If none can be created, the run fails.
2. **`BOOKINGS` attempts**, each by a randomly chosen one of this run's users:
   - Decides first what this customer will do: with probability `DECLINE_RATE` pay with the declined test card `4000000000000002`, with `ABANDON_RATE` give up after holding, otherwise pay with `4111111111111111`.
   - Picks a day (today to +6, Asia/Dhaka) and a movie, and lists that movie's shows. Shows starting within 5 minutes are skipped (booking-svc refuses holds for started shows). If the movie has none, it tries the other movies. If no movie has a show that day, it tries another day. If no day has one, the run **stops** and says so (has the catalog seed run?).
   - Picks a show; evening shows (from 17:00 Dhaka) are 3 times as likely as earlier ones.
   - Reads the seat map and picks 1–4 **side-by-side `AVAILABLE` seats in one row**. If that many aren't free together, it settles for fewer.
   - Holds them. On `409 SEAT_TAKEN` it reads the map again and picks other seats, at most 3 more times.
   - Then pays (`201` → confirmed, booking-svc sends the e-ticket), or is declined (`402`, booking-svc releases the hold), or releases the hold itself (`DELETE`).
   - Waits a random `DELAY_MIN_MS`–`DELAY_MAX_MS` between actions, like a person.
3. Prints a **summary** line and exits.

Outcomes per attempt:

| Outcome | Meaning | Counts as failure |
|---|---|---|
| `confirmed` | Booking `CONFIRMED` | no |
| `declined` | `402 PAYMENT_DECLINED` (booking `FAILED`) | no |
| `abandoned` | Hold released with `DELETE` | no |
| `seat_taken` | `409 SEAT_TAKEN` 4 times in a row, or at booking time | no |
| `hold_expired` | `409 HOLD_EXPIRED` at booking time | no |
| `sold_out` | No free seat at all in the chosen show | no |
| `rejected` | Any other 4xx (e.g. the show started meanwhile); logged as `warn` | no |
| `error` | 5xx, or no answer (refused, timeout) | **yes** |
| `stopped` | SIGTERM/SIGINT arrived during this attempt | no |

**Exit code:** `0`, or `1` when **more than half** of the attempts ended in `error`, so the CronJob fails and alerting can see it. Also `1` when no user could be created, when no day has a show, or when the configuration is invalid. Business outcomes never fail the run.

**SIGTERM / SIGINT (Ctrl+C):** the current HTTP call finishes, the pause is cut short, a hold the run still owns is released, the summary is printed, and the process exits with the rule above.

**HTTP:** 10 s timeout per request (a booking may take a few seconds inside booking-svc: payment 2 s + one retry). A GET that gets a 5xx or no answer is retried once after 0.5 s. POST and DELETE are never retried (§2.2: only idempotent calls).

## Logs

JSON lines on stdout (`ts`, `level`, `service: data-generator`, `msg`, fields):

| `msg` | Fields |
|---|---|
| `api call` | one per HTTP request: `request_id`, `method`, `path`, `status` (0 = no answer), `duration_ms`. Bodies are never logged |
| `user created` / `user not created` | `user` masked (`g***@example.com`) |
| `booking attempt` | `attempt`, `user` (masked), `intent`, `date`, `show_id`, `seats`, `seat_count`, `retries`, `card_last4`, `booking_id`, `outcome`; for errors `code`, `status`, `request_id` |
| `summary` | `attempts`, `outcomes` (every outcome above with its count), `users_created`, `duration_s`, `stopped_early`, `no_users`, `no_shows`, `exit_code` |

Never in the logs: passwords, tokens, full card numbers, full email addresses (tests check this).

## SEED: reproducible runs

With `SEED` set, every attempt uses its own random generator seeded with `SEED:attempt-<n>`. So attempt 4 makes the same choices whatever happened in attempt 3: same user slot, same intent (pay / decline / abandon), same day offset, movie, show, seat count and pauses. Without `SEED`, every run is different.

What still differs between two runs with the same `SEED`:
- **The exact seats.** The first run booked its seats, so they are `BOOKED` now. The generator only picks `AVAILABLE` seats, so the second run picks from a smaller list and ends up on others, usually the next free ones. An abandoned attempt gets the same seats, because they were released.
- **`SEAT_TAKEN`** can only happen when someone else (a person in the browser, another generator) takes a seat between the map read and the hold. That depends on timing, not on the seed.
- **The clock:** "today", and which of today's shows have already started, depend on when it runs. On another day the same offsets are other dates.
- Emails and passwords never come from the seed (they come from `secrets`), so a second run can't hit `409 EMAIL_TAKEN`.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `BASE_URL` | — (required) | Where the public API is: locally the Vite dev server `http://localhost:5173` (proxies `/api`); in the cluster the gateway |
| `BOOKINGS` | `20` | Booking attempts per run |
| `NEW_USERS` | `3` | Users registered per run (at least 1) |
| `SEED` | unset | Any text; makes the choices repeatable (see above) |
| `DELAY_MIN_MS` / `DELAY_MAX_MS` | `200` / `1500` | Random pause between actions |
| `DECLINE_RATE` | `0.05` | Share of attempts that pay with the declined card |
| `ABANDON_RATE` | `0.10` | Share of attempts that release the hold instead of paying |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |
| `TEST_BASE_URL` | — | Tests only: enables the integration test |

Invalid values (not a number, a rate outside 0–1, `DECLINE_RATE + ABANDON_RATE > 1`, `DELAY_MIN_MS > DELAY_MAX_MS`) stop the run with exit 1 before any request. `.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Layout

```
src/data_generator/__main__.py   python -m data_generator: config, SIGTERM/SIGINT → stop event, run, summary, exit code
src/data_generator/config.py     env → Config, with validation
src/data_generator/api.py        Api interface (one method per route), HttpApi (urllib), ApiError
src/data_generator/picker.py     pure choices: Dhaka days, bookable shows, evening weighting, adjacent seats, intent
src/data_generator/generator.py  the flow: users, attempts, retries, outcomes, hold clean-up, Summary, exit_code()
src/data_generator/logs.py       JSON log formatter, email masking
tests/fakes.py                   FakeApi: an in-memory cinema behind the Api interface
tests/test_generator.py          the flow with FakeApi and fixed seeds
tests/test_picker.py             seat runs, show/day choice, rates
tests/test_api.py                HttpApi against a local http.server (headers, errors, retry rule, log has no bodies)
tests/test_config.py             env parsing
tests/test_integration.py        real stack, skipped unless TEST_BASE_URL is set
```

## Setup, test, lint (PowerShell, from `tools/data-generator`)

```powershell
py -3.14 -m venv .venv
```
```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```
Unit tests (the integration test shows as skipped):
```powershell
.\.venv\Scripts\python.exe -m pytest
```
Lint:
```powershell
.\.venv\Scripts\ruff.exe check .; .\.venv\Scripts\ruff.exe format --check .
```
Integration test (stack running, see below): registers 1 user, makes 3 attempts that all try to pay, expects at least one `confirmed` and no `error`:
```powershell
$env:TEST_BASE_URL = "http://localhost:5173"
.\.venv\Scripts\python.exe -m pytest -v tests/test_integration.py
```

## Run against the local stack (PowerShell)

Everything a browser customer needs must be running (docs/WORKFLOW.md §4, services/frontend/README.md "Run with the services"):

| What | Port | Containers |
|---|---|---|
| user-svc | 8081 | `matinee-users-pg` |
| catalog-svc (`npm run build`, `npm run seed` first) | 8082 | `matinee-catalog-mongo` |
| payment-svc | 8083 | `matinee-payments-pg` |
| booking-svc | 8084 | `matinee-bookings-pg`, `matinee-redis`, `matinee-rabbitmq` |
| notification-svc | 8085 | `matinee-mailpit` (UI http://localhost:8025) |
| frontend dev server (`npm run dev` in `services/frontend`) | 5173 | — |

The generator talks only to `BASE_URL` (the Vite proxy forwards `/api/users`, `/api/catalog`, `/api/booking`). Then, from `tools/data-generator`:

```powershell
$env:BASE_URL = "http://localhost:5173"
.\.venv\Scripts\python.exe -m data_generator
```

### Walkthrough

**1. Ten attempts → summary.**
```powershell
$env:BASE_URL = "http://localhost:5173"; $env:BOOKINGS = "10"; $env:SEED = "demo-1"
.\.venv\Scripts\python.exe -m data_generator > run1.log; "exit code: $LASTEXITCODE"
Get-Content run1.log | Select-String '"msg": "summary"'
```
Takes about a minute (the pauses). The last line looks like `"attempts": 10, "outcomes": {"confirmed": 9, "declined": 0, "abandoned": 1, …, "error": 0, …}, "users_created": 3, …, "exit_code": 0`. Delete `run1.log` when done (it holds no secrets, but it's not for Git).

**2. One e-ticket per confirmed booking.** Open http://localhost:8025: one new "Your Matinee e-ticket" per `confirmed` attempt, to `gen-…@example.com`, with the booking id from the log line. Count them from the shell:
```powershell
(Get-Content run1.log | Select-String '"outcome": "confirmed"').Count
(Invoke-RestMethod "http://localhost:8025/api/v1/messages?limit=1").total   # grew by that number
```

**3. The seats are BOOKED.** Take a `show_id` and `seats` from a confirmed line, open http://localhost:5173 → that movie → that day → that show: those seats are grey (BOOKED). An abandoned attempt's seats are free again. The same from the shell:
```powershell
$m = Invoke-RestMethod "http://localhost:5173/api/booking/shows/<show_id>/seats"
($m.seats | Where-Object state -eq BOOKED).id -join ","
```

**4. Same SEED again.**
```powershell
.\.venv\Scripts\python.exe -m data_generator > run2.log
```
Compare the `booking attempt` lines of `run1.log` and `run2.log`: attempt by attempt the intent, show, seat count and outcome are the same; the seats are different (the first run's seats are BOOKED now; see "SEED" above). The abandoned attempt has exactly the same seats.

**5. booking-svc down → non-zero exit.** Stop booking-svc (Ctrl+C in its window), then:
```powershell
$env:BOOKINGS = "5"; .\.venv\Scripts\python.exe -m data_generator; "exit code: $LASTEXITCODE"
```
Every attempt logs `"status": 502` (the Vite proxy's answer when booking-svc is not there; each seat-map GET is tried twice), the summary has `"error": 5` and the exit code is `1`. Start booking-svc again.

Optional: press **Ctrl+C** during a run. You'll see `stop requested`, the attempt as `"outcome": "stopped"`, `hold released` if it was holding seats, and the summary.

## Container (docker compose)

`Dockerfile`: `python:3.14.11-slim-trixie`, installed into `/opt/venv` (no pip at runtime, ADR-066), uid 10001, read-only root FS, no port and no healthcheck (it runs once). In the compose stack it is under profile `tools` and goes through the gateway (`BASE_URL=http://gateway:8000`), as the CronJob will:
```powershell
docker compose --profile tools run --rm data-generator; "exit code: $LASTEXITCODE"
```
`BOOKINGS`, `NEW_USERS` and `SEED` are taken from the shell or `.env`. Measured run: 20 attempts → 17 confirmed, 3 abandoned, exit 0, 17 e-tickets in Mailpit (http://localhost:8025).

## Later (not in this task)

- The CronJob manifest (working hours, `BASE_URL` = the gateway inside the cluster; schedule in BUILD_PLAN open items).

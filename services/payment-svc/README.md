# payment-svc

Mock payment service: approves every card except `4000000000000002`, idempotent by key (ADR-009). Internal only; booking-svc is its only caller. Python 3.14 + FastAPI, served by uvicorn.

**Status:** skeleton. Only the platform endpoints exist; `/payments` and PostgreSQL come next.

## Endpoints

| Method | Path | Response |
|---|---|---|
| GET | `/healthz` | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | `200 {"status":"ok"}`: ready for traffic (will check PostgreSQL later) |
| GET | `/metrics` | Prometheus text: `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), plus `process_*` on Linux |

Every response carries `X-Request-ID` (the caller's value, or a new UUID). Each request writes one JSON log line to stdout. FastAPI's `/docs` pages are switched off.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |

`.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Layout

```
src/payment_svc/__main__.py  entry point: logging, uvicorn with graceful shutdown (SIGTERM/SIGINT, max 20 s)
src/payment_svc/app.py       create_app(): middleware (request ID, log line, metrics) and routes
src/payment_svc/logs.py      JSON log formatter
src/payment_svc/metrics.py   Prometheus registry, counter and histogram
tests/test_health.py
pyproject.toml               dependencies (pinned), pytest and ruff settings
```

## Run, test, lint (PowerShell, from `services/payment-svc`)

One-time setup: a virtual environment with the service and its dev tools installed:
```powershell
py -3.14 -m venv .venv
```
```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```
Run:
```powershell
.\.venv\Scripts\python.exe -m payment_svc
```
```powershell
$env:PORT = "8081"; .\.venv\Scripts\python.exe -m payment_svc
```
In a second terminal:
```powershell
Invoke-RestMethod http://localhost:8080/healthz
```
Stop with **Ctrl+C**.

```powershell
.\.venv\Scripts\python.exe -m pytest
```
```powershell
.\.venv\Scripts\ruff.exe check .; .\.venv\Scripts\ruff.exe format --check .
```
`ruff format .` (without `--check`) fixes formatting.

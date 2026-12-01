# notification-svc

Background worker: will consume `booking.confirmed` from RabbitMQ and send the e-ticket (Mailpit in DEV, log line in PROD). It has no business API. Python 3.14.

**Status:** skeleton. Only the health/metrics server exists; the RabbitMQ consumer (pika) comes next.

## Why it has an HTTP server

Kubernetes checks the worker with probes and Prometheus scrapes its metrics, both over HTTP. The consumer will block the main thread, so Python's built-in `http.server` runs in a background thread and answers only the three paths below. No web framework is needed.

## Endpoints

| Method | Path | Response |
|---|---|---|
| GET | `/healthz` | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | `200 {"status":"ok"}`: ready (will check RabbitMQ later) |
| GET | `/metrics` | Prometheus text: `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), plus `process_*` on Linux |

Any other path returns `404` with the §2.2 error body. Every response carries `X-Request-ID`. Each request writes one JSON log line to stdout.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port of the health/metrics server |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |

`.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Layout

```
src/notification_svc/__main__.py  entry point: signals, starts the HTTP thread, waits, shuts down (max 20 s)
src/notification_svc/health.py    HealthServer + handler for /healthz, /readyz, /metrics
src/notification_svc/logs.py      JSON log formatter
src/notification_svc/metrics.py   Prometheus registry, counter and histogram
tests/test_health.py
pyproject.toml                    dependencies (pinned), pytest and ruff settings
```

## Run, test, lint (PowerShell, from `services/notification-svc`)

One-time setup:
```powershell
py -3.14 -m venv .venv
```
```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```
Run:
```powershell
.\.venv\Scripts\python.exe -m notification_svc
```
In a second terminal:
```powershell
Invoke-RestMethod http://localhost:8080/healthz
```
Stop with **Ctrl+C**: `shutting down`, then `stopped`.

```powershell
.\.venv\Scripts\python.exe -m pytest
```
```powershell
.\.venv\Scripts\ruff.exe check .; .\.venv\Scripts\ruff.exe format --check .
```

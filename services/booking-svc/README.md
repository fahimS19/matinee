# booking-svc

Seat maps, seat holds (Redis) and bookings (PostgreSQL); calls catalog-svc and payment-svc and publishes `booking.confirmed` to RabbitMQ. Go, standard `net/http`. Same folder layout as user-svc.

**Status:** skeleton. Only the platform endpoints exist; the booking API (§2.4) and data stores come next.

## Endpoints

| Method | Path | Response |
|---|---|---|
| GET | `/healthz` | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | `200 {"status":"ok"}`: ready for traffic (will check PostgreSQL, Redis, RabbitMQ later) |
| GET | `/metrics` | Prometheus text: `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), plus `go_*` and `process_*` |

Every response carries `X-Request-ID` (the caller's value, or a new UUID). Each request writes one JSON log line to stdout.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |

`.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Layout

```
main.go                       config, logger, server start, graceful shutdown (SIGTERM/SIGINT, max 20 s)
internal/server/server.go     routes and handlers
internal/server/middleware.go request ID, log line, Prometheus metrics
internal/server/requestid.go  UUID v4 generator
internal/server/server_test.go
```

## Run, test, lint (PowerShell, from `services/booking-svc`)

```powershell
go run .
```
```powershell
$env:PORT = "8081"; go run .
```
In a second terminal:
```powershell
Invoke-RestMethod http://localhost:8080/healthz
```
Stop with **Ctrl+C**: `shutting down`, then `stopped`.

```powershell
go test ./...
```
```powershell
gofmt -l .; go vet ./...
```
`gofmt -l .` must print nothing (it lists badly formatted files; fix them with `gofmt -w .`).

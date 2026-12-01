# user-svc

Registers users, logs them in and issues RS256 JWTs (ARCHITECTURE.md §2.3). Go, standard `net/http`.

**Status:** skeleton. Only the platform endpoints exist; register/login/me come next.

## Endpoints

| Method | Path | Response |
|---|---|---|
| GET | `/healthz` | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | `200 {"status":"ok"}`: ready for traffic (will check PostgreSQL later) |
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

## Run, test, lint (PowerShell, from `services/user-svc`)

```powershell
go run .
```
```powershell
$env:PORT = "8081"; $env:LOG_LEVEL = "debug"; go run .
```
In a second terminal:
```powershell
Invoke-RestMethod http://localhost:8080/healthz
```
```powershell
(Invoke-WebRequest http://localhost:8080/metrics).Content | Select-String http_requests_total
```
Stop with **Ctrl+C**: you'll see a `shutting down` log line, then `stopped`.

```powershell
go test ./...
```
```powershell
gofmt -l .; go vet ./...
```
`gofmt -l .` must print nothing (it lists badly formatted files; fix them with `gofmt -w .`).

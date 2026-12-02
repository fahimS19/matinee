# user-svc

Registers users, logs them in and issues RS256 JWTs (ARCHITECTURE.md §2.3). Go, standard `net/http`, PostgreSQL through `pgx` v5.

## Endpoints

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/users/register` | `{email, password, name}` | `201 {id, email}` · `400 VALIDATION_ERROR` · `409 EMAIL_TAKEN` |
| POST | `/api/users/login` | `{email, password}` | `200 {token, expiresAt}` · `400 VALIDATION_ERROR` · `401 INVALID_CREDENTIALS` |
| GET | `/api/users/me` | header `Authorization: Bearer <token>` | `200 {id, email, name, createdAt}` · `401 UNAUTHORIZED` |
| GET | `/healthz` | | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | | `200 {"status":"ok"}` when PostgreSQL answers within 2 s, else `503 {"status":"unavailable"}` |
| GET | `/metrics` | | Prometheus text: `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), plus `go_*` and `process_*` |

Rules:
- Email is trimmed and lowercased, must be a plain address (`ana@example.com`), ≤ 254 characters, unique.
- Password: at least 8 characters and at most 72 bytes (bcrypt's limit). Stored only as a bcrypt hash (cost 10).
- Name: required after trimming, ≤ 100 characters.
- Unknown email and wrong password give the same `401 INVALID_CREDENTIALS` response (and take about as long), so nobody can probe which emails exist.
- Token: RS256, claims `sub` (user id), `email`, `iat`, `exp` (60 min), `iss` = `matinee-user-svc`. `expiresAt` and `createdAt` are RFC 3339 UTC.
- Errors: `{"error":{"code":"...","message":"..."}}`. Unexpected failures: `500 INTERNAL` (cause logged with `request_id`).

Every response carries `X-Request-ID` (the caller's value, or a new UUID). Each request writes one JSON log line to stdout. Passwords, hashes, tokens and `DATABASE_URL` are never logged.

## Database

Table `users` in database `users`, login `user_svc` (ARCHITECTURE.md §2.5). The service runs `internal/store/schema.sql` (embedded, `CREATE TABLE IF NOT EXISTS`) at every startup, retrying every 2 s for up to 30 s while PostgreSQL is unreachable, then exits. It never creates the database or the login: the platform does (ADR-035).

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |
| `DATABASE_URL` | — (required) | PostgreSQL URL for database `users`, login `user_svc` |
| `JWT_PRIVATE_KEY_FILE` | — (required) | PEM RSA private key used to sign tokens |
| `JWT_PUBLIC_KEY_FILE` | — (required) | PEM RSA public key used to verify tokens on `/me` |

The service stops at startup (exit 1) if a key file is missing or invalid, or `DATABASE_URL` is unset. `.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Layout

```
main.go                         config, logger, keys, database pool + schema, server start, graceful shutdown (SIGTERM/SIGINT, max 20 s)
healthcheck.go                  `healthcheck` subcommand for Docker's HEALTHCHECK (GET /readyz); healthcheck_test.go tests it
Dockerfile, .dockerignore       image build (see Container)
internal/auth/password.go       bcrypt hash / check
internal/auth/token.go          RS256 issue / verify
internal/store/store.go         PostgreSQL access (pgxpool)
internal/store/schema.sql       the users table, embedded into the binary
internal/server/server.go       routes, /healthz, /readyz, UserStore interface
internal/server/users.go        register, login, me
internal/server/middleware.go   request ID, log line, Prometheus metrics
internal/server/requestid.go    UUID v4 generator
internal/server/*_test.go, internal/auth/*_test.go   tests (a fake store, no database needed)
```

## Run locally (PowerShell, from `services/user-svc`)

**1. Dev key pair** (once). `openssl` ships with Git for Windows. The `keys/` folder is git-ignored.
```powershell
New-Item -ItemType Directory -Force keys | Out-Null
& "C:\Program Files\Git\usr\bin\openssl.exe" genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out keys/jwt-private.pem
& "C:\Program Files\Git\usr\bin\openssl.exe" pkey -in keys/jwt-private.pem -pubout -out keys/jwt-public.pem
```

**2. Temporary PostgreSQL** (Docker Desktop running). The password is random and lives only in this PowerShell session.
```powershell
$env:USER_SVC_DB_PASSWORD = [guid]::NewGuid().ToString("N")
docker run -d --name matinee-users-pg -e POSTGRES_DB=users -e POSTGRES_USER=user_svc -e POSTGRES_PASSWORD=$env:USER_SVC_DB_PASSWORD -p 5432:5432 postgres:18.7-alpine3.24
```
Remove it when done: `docker rm -f matinee-users-pg`.

**3. Environment and start** (same PowerShell window):
```powershell
$env:DATABASE_URL = "postgres://user_svc:$($env:USER_SVC_DB_PASSWORD)@localhost:5432/users?sslmode=disable"
$env:JWT_PRIVATE_KEY_FILE = "keys/jwt-private.pem"
$env:JWT_PUBLIC_KEY_FILE = "keys/jwt-public.pem"
go run .
```
You should see `database schema ready` and then `server starting`.

**4. Try it** (in a second window; Windows PowerShell 5.1 throws on 4xx/5xx, so error statuses are read in `catch`):
```powershell
$register = @{ email = "Ana@Example.com"; password = "s3cret-pass"; name = "Ana" } | ConvertTo-Json
Invoke-RestMethod -Method Post http://localhost:8080/api/users/register -ContentType application/json -Body $register

$login = Invoke-RestMethod -Method Post http://localhost:8080/api/users/login -ContentType application/json -Body (@{ email = "ana@example.com"; password = "s3cret-pass" } | ConvertTo-Json)
$login

Invoke-RestMethod http://localhost:8080/api/users/me -Headers @{ Authorization = "Bearer $($login.token)" }

try { Invoke-RestMethod http://localhost:8080/api/users/me } catch { $_.Exception.Response.StatusCode.value__ }   # 401
```
Readiness follows the database:
```powershell
docker stop matinee-users-pg
try { Invoke-RestMethod http://localhost:8080/readyz } catch { $_.Exception.Response.StatusCode.value__ }   # 503
docker start matinee-users-pg
Invoke-RestMethod http://localhost:8080/readyz   # ok again after a few seconds
```

Stop the service with **Ctrl+C**: you'll see `shutting down`, then `stopped`.

## Test and lint

```powershell
go test ./...
```
```powershell
gofmt -l .; go vet ./...
```
`gofmt -l .` must print nothing (it lists badly formatted files; fix them with `gofmt -w .`).

## Container

`Dockerfile`: built with `golang:1.27.4-alpine3.24` (static binary, `CGO_ENABLED=0`), run on `gcr.io/distroless/static:nonroot` pinned by digest: uid 65532, no shell, read-only root FS, port 8080. `schema.sql` is embedded in the binary.

Healthcheck: distroless has no curl, so the image's `HEALTHCHECK` runs `/app healthcheck`: the binary itself GETs `http://127.0.0.1:$PORT/readyz` (2 s timeout) and exits 0 on 200, else 1 (`healthcheck.go`, tested in `healthcheck_test.go`; ADR-043). Kubernetes uses its own HTTP probe instead.

In docker compose (README.md "Run locally") the keys are compose secrets: `JWT_PRIVATE_KEY_FILE=/run/secrets/jwt_private_key`, `JWT_PUBLIC_KEY_FILE=/run/secrets/jwt_public_key` (from the git-ignored `keys/` at the repo root), and the database login `user_svc` owns database `users`.
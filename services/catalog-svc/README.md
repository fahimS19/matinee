# catalog-svc

Movies, halls and shows (times, price, seat layout). Node.js 24 + TypeScript + Fastify, MongoDB through the official `mongodb` driver (no Mongoose).

All routes are public: this service has no authentication and needs no JWT key (ADR-037).

## Endpoints

| Method | Path | Response |
|---|---|---|
| GET | `/api/catalog/movies` | `200 [{id, title, genre[], durationMin, rating, posterUrl}]`, sorted by id |
| GET | `/api/catalog/movies/{movieId}` | `200 {id, title, genre[], durationMin, rating, posterUrl, synopsis}` · `404 NOT_FOUND` |
| GET | `/api/catalog/movies/{movieId}/shows?date=YYYY-MM-DD` | `200 [show]` of that movie on that day · `400 VALIDATION_ERROR` · `404 NOT_FOUND` (unknown movie) |
| GET | `/api/catalog/shows/{showId}` | `200 show` · `404 NOT_FOUND`. Used by booking-svc |
| GET | `/api/catalog/shows?date=YYYY-MM-DD` | `200 [show]` of every movie on that day · `400 VALIDATION_ERROR`. Used by the data export |
| GET | `/healthz` | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | `200 {"status":"ok"}` when MongoDB answers within 2 s, else `503 {"status":"unavailable"}` |
| GET | `/metrics` | Prometheus text: `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), plus `process_*` and `nodejs_*` |

A show is:
```json
{
  "id": "sh-2026-12-03-h2-1830",
  "movieId": "mv-005",
  "movieTitle": "The Quiet Market",
  "hallId": "hall-2",
  "startsAt": "2026-12-03T12:30:00.000Z",
  "priceCents": 55000,
  "currency": "BDT",
  "layout": { "rows": 8, "seatsPerRow": 10 },
  "capacity": 80
}
```

Rules:
- `date` is required and must be a real calendar day `YYYY-MM-DD`. It means a day in **Asia/Dhaka** (UTC+06:00, no daylight saving): `2026-12-03` covers `2026-12-02T18:00Z` up to (not including) `2026-12-03T18:00Z`, so a 00:30 show belongs to the Dhaka day it starts on.
- `startsAt` is stored as a UTC date and returned as ISO 8601 UTC. Show lists are sorted by `startsAt`.
- `capacity` = `rows × seatsPerRow` of the show's hall. Seat ids are row letter + number, `A1` … `H10`.
- A known movie with no shows that day gives `200 []`.
- Errors: `{"error":{"code":"...","message":"..."}}`: `400 VALIDATION_ERROR` (Fastify's JSON-schema validation of path and query), `404 NOT_FOUND` (unknown id or route), `500 INTERNAL` (cause logged with `request_id`).

Every response carries `X-Request-ID` (the caller's value, or a new UUID). Each request writes one JSON log line to stdout. `MONGODB_URI` is never logged.

## Database

Database `catalog` (fixed in code), collections `movies`, `halls`, `shows` (ARCHITECTURE.md §2.5); `_id` values are stable strings and the API returns them as `id`. At every startup the service connects and creates the indexes `shows {startsAt: 1}` and `shows {movieId: 1, startsAt: 1}` (`createIndexes` does nothing when they exist), retrying every 2 s for up to 30 s while MongoDB is unreachable, then exits 1. Same rule as the PostgreSQL schema step of the Go services (ADR-035).

## Seed

`npm run seed` (after `npm run build`, so the built image can run it as a Kubernetes Job later) loads:
- 6 fictional movies `mv-001` … `mv-006` (poster paths like `/posters/mv-001.jpg`, no external URLs);
- 3 halls `hall-1` … `hall-3`, 8 rows × 10 seats;
- shows for today and the next 7 days (Asia/Dhaka): hall 1 at 10:00 13:30 17:00 20:30, hall 2 at 11:00 14:30 18:30, hall 3 at 12:30 16:00 19:30 23:00; BDT 400 (`40000`) before 17:00, BDT 550 (`55000`) from 17:00. Id `sh-<date>-h<hall>-<HHMM>`, e.g. `sh-2026-12-03-h1-1830`.

Every document is upserted by `_id` and its content depends only on its own date, so running the seed again (the same day or later) never duplicates anything; a later run only adds the new days. Nothing is ever deleted (ADR-036). It uses the same connect-and-retry step as the service.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |
| `MONGODB_URI` | — (required) | MongoDB connection string (server + login); the database name is always `catalog` |

The service and the seed stop at startup (exit 1) if `MONGODB_URI` is unset. `.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Layout

```
src/app.ts          buildApp(): logger, request ID, per-request log + metrics, error format, /healthz /readyz /metrics
src/routes.ts       the five catalog routes, their JSON schemas, show view (movie title + layout + capacity)
src/repository.ts   document types, CatalogRepository interface, MongoDB implementation, indexes
src/mongo.ts        connect + create indexes with retry (server and seed)
src/dhaka.ts        Asia/Dhaka calendar day ↔ UTC
src/seed-data.ts    sample movies, halls, shows (pure functions)
src/seed.ts         npm run seed: upserts the sample data
src/log.ts          JSON log line for code outside Fastify (startup, seed)
src/metrics.ts      Prometheus registry, counter and histogram
src/server.ts       reads env, connects, starts listening, graceful shutdown (SIGTERM/SIGINT, max 20 s), closes MongoDB
test/*.test.ts      routes, health, Dhaka days, seed data (in-memory fake repository, no MongoDB needed)
tsconfig.json       type-check settings (src + test); tsconfig.build.json compiles src only to dist/
```

## Run locally (PowerShell, from `services/catalog-svc`)

**1. Temporary MongoDB** (Docker Desktop running). The password is random and lives only in this PowerShell session.
```powershell
$env:CATALOG_DB_PASSWORD = [guid]::NewGuid().ToString("N")
docker run -d --name matinee-catalog-mongo -e MONGO_INITDB_ROOT_USERNAME=catalog -e MONGO_INITDB_ROOT_PASSWORD=$env:CATALOG_DB_PASSWORD -p 27017:27017 mongo:8.0.38-noble
```
Remove it when done: `docker rm -f matinee-catalog-mongo`.

**2. Build, seed, start** (same PowerShell window):
```powershell
npm ci
npm run build
$env:MONGODB_URI = "mongodb://catalog:$($env:CATALOG_DB_PASSWORD)@localhost:27017/?authSource=admin"
npm run seed
npm start
```
The seed prints one `seeded` line per collection; run it a second time and `inserted` is 0. The service prints `database indexes ready`, then listens on 8080.

**3. Try it** (in a second window; Windows PowerShell 5.1 throws on 4xx/5xx, so error statuses are read in `catch`):
```powershell
$today = [DateTime]::UtcNow.AddHours(6).ToString("yyyy-MM-dd")   # today in Asia/Dhaka

Invoke-RestMethod http://localhost:8080/api/catalog/movies | Format-Table
Invoke-RestMethod http://localhost:8080/api/catalog/movies/mv-001
Invoke-RestMethod "http://localhost:8080/api/catalog/movies/mv-001/shows?date=$today" | Format-Table id, startsAt, hallId, priceCents
Invoke-RestMethod "http://localhost:8080/api/catalog/shows?date=$today" | Format-Table id, movieTitle, startsAt, capacity
$showId = (Invoke-RestMethod "http://localhost:8080/api/catalog/shows?date=$today")[0].id
Invoke-RestMethod "http://localhost:8080/api/catalog/shows/$showId" | ConvertTo-Json

try { Invoke-RestMethod http://localhost:8080/api/catalog/movies/mv-999 } catch { $_.Exception.Response.StatusCode.value__ }                # 404
try { Invoke-RestMethod http://localhost:8080/api/catalog/shows/sh-nope } catch { $_.Exception.Response.StatusCode.value__ }               # 404
try { Invoke-RestMethod "http://localhost:8080/api/catalog/shows?date=2026-13-01" } catch { $_.Exception.Response.StatusCode.value__ }    # 400
try { Invoke-RestMethod http://localhost:8080/api/catalog/shows } catch { $_.Exception.Response.StatusCode.value__ }                      # 400
```
Readiness follows the database:
```powershell
docker stop matinee-catalog-mongo
try { Invoke-RestMethod http://localhost:8080/readyz } catch { $_.Exception.Response.StatusCode.value__ }   # 503
docker start matinee-catalog-mongo
Invoke-RestMethod http://localhost:8080/readyz   # ok again after a few seconds
```

Stop the service with **Ctrl+C**: you'll see `shutting down`, then `stopped`.

## Test and lint

```powershell
npm test
```
```powershell
npm run lint
```
`lint` runs ESLint and then the TypeScript compiler in check-only mode (`tsc --noEmit`).

## Container

`Dockerfile`: the build stage (`node:24.23.0-alpine3.24`) runs `npm ci`, `npm run build`, `npm prune --omit=dev`; the runtime (same base, `apk upgrade`, npm/npx/corepack removed: ADR-066) has only `dist/`, production `node_modules` and `package.json`, runs as user `node` (uid 1000) on a read-only root FS, and starts with `node dist/server.js` (not `npm start`: npm writes to `$HOME`). `HEALTHCHECK`: busybox `wget` on `/readyz`.

The seed is the same image with `node dist/seed.js`: the `catalog-seed` one-shot in docker compose, which catalog-svc waits for. In compose the login is `catalog_svc` (`readWrite` on `catalog` only, ADR-043): `MONGODB_URI=mongodb://catalog_svc:…@mongo:27017/catalog?authSource=catalog`.

## Deployment

A merge to `main` that changes this folder gives catalog-svc a new image tag. Jenkins (job `services`) checks, builds and pushes it to ECR, commits the tag to `deploy/apps/catalog-svc/overlays/dev`, waits until DEV runs it and passes the smoke test (`GET /api/catalog/movies` → 200), then asks for approval and commits the same tag to the PROD overlay (ADR-019, ADR-058).

In each cluster Argo Rollouts then releases it as a canary (ADR-061). It sends 20 % of the `/api/catalog` traffic to the new pod, checks it in Prometheus (5xx share ≤ 5 %, p95 ≤ 2.5 s, template `http-canary`), then 50 % and checks again, then 100 %. A failed check aborts the release and all traffic stays on the old pods.
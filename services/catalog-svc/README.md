# catalog-svc

Movies, halls and shows (times, price, seat layout). Node.js 24 + TypeScript + Fastify.

**Status:** skeleton. Only the platform endpoints exist; the catalog API (§2.4) and MongoDB come next.

## Endpoints

| Method | Path | Response |
|---|---|---|
| GET | `/healthz` | `200 {"status":"ok"}`: process is alive (liveness) |
| GET | `/readyz` | `200 {"status":"ok"}`: ready for traffic (will check MongoDB later) |
| GET | `/metrics` | Prometheus text: `http_requests_total`, `http_request_duration_seconds` (labels `method`, `route`, `status`), plus `process_*` and `nodejs_*` |

Every response carries `X-Request-ID` (the caller's value, or a new UUID). Each request writes one JSON log line to stdout (Fastify's logger, pino, with fields renamed to match §2.2).

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | Listen port |
| `LOG_LEVEL` | `info` | `debug` / `info` / `warn` / `error` |

`.env.example` lists sample values. Nothing loads it automatically; set variables in the shell.

## Layout

```
src/app.ts         buildApp(): logger, request ID, per-request log + metrics, routes
src/metrics.ts     Prometheus registry, counter and histogram
src/server.ts      reads env, starts listening, graceful shutdown (SIGTERM/SIGINT, max 20 s)
test/health.test.ts
tsconfig.json      type-check settings (src + test); tsconfig.build.json compiles src only to dist/
```

## Run, test, lint (PowerShell, from `services/catalog-svc`)

```powershell
npm ci
```
```powershell
npm run build; npm start
```
```powershell
$env:PORT = "8081"; npm start
```
In a second terminal:
```powershell
Invoke-RestMethod http://localhost:8080/healthz
```
Stop with **Ctrl+C**: you'll see `shutting down`, then `stopped`.

```powershell
npm test
```
```powershell
npm run lint
```
`lint` runs ESLint and then the TypeScript compiler in check-only mode (`tsc --noEmit`).

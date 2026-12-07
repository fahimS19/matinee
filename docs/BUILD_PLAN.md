# Matinee — Build Plan

Order of work, status and open items. Update the checkboxes and the status log as work lands. Dates are 2026.

Rule of order: each layer depends on the one before it — app → containers → DEV cluster → PROD infra → GitOps → CI/CD → observability → reliability/security/data → handover.

---

## Key dates

| Date | Milestone | Must show |
|---|---|---|
| Tue 1 Dec | Kickoff | Selection sheet row, private repo (lead as collaborator), first commit = application code only, Redmine project |
| **Fri 4 Dec** | **Checkpoint 1 — Plan approved** | App running locally; BRD, WBS, Project Plan, Technical Specification v1; Redmine Epics/Stories/Tasks; Databricks account + data path tested once |
| **Fri 11 Dec** | **Checkpoint 2 — Platform live** | DEV (Vagrant VM) and PROD (AWS) built from code; every service on Kubernetes; tags and names per rules |
| Wed 16 Dec | No work (Victory Day) | Server stopped |
| **Fri 18 Dec** | **Checkpoint 3 — Safe changes, visible health** | Change reaches PROD automatically: tested, scanned, same build, with approval; bad release rolled back without downtime; health of every service; alert fires; measured SLO |
| **Thu 24 Dec, 17:00** | **Checkpoint 4 — Ready for handover + final freeze** | Backup + restore proven; failures rehearsed; RTO/RPO stated; secured; daily data flow + report; cost known; Operations Runbook, Recovery Plan and Test Report, Cost Report, final Technical Specification, all decision records; tag `v1.0.0`; release declaration + ≤ 8 slides on Redmine. No changes afterwards |
| Fri 25 Dec | No work (Christmas) | Server stopped |
| Mon 28 or Tue 29 Dec | Final presentation (order shared after CP4) | Platform restarted before the slot; live demo, Q&A, live destroy; clean-up proof, reflection, close tickets the same day |

Schedule changed on 4 Dec (19 working days; the old 28 Dec feature freeze, 29 Dec final freeze and 30 Dec presentation are gone). Day-by-day tickets: `docs/redmine-plan.md` v1.1.

---

## Phase 0 — Kickoff (Tue 1 Dec)

- [ ] Row in the selection sheet: Movie / Cinema Booking, `matinee`, own code
- [x] Private GitHub repository created
- [ ] Engineering lead added as collaborator
- [ ] Redmine project ready; Epics `W1`–`W4` created
- [ ] AWS: new access key, MFA on
- [ ] Databricks Free Edition account created
- [x] First application-code commit (skeleton services, **no Docker/K8s/IaC/pipeline files**)

## Phase 1 — Application and plan (Wed 2 – Fri 4 Dec) → Checkpoint 1

Service build order (each depends on the contracts of the previous ones):

| # | Component | Done when |
|---|---|---|
| 1 | Shared contracts | ARCHITECTURE.md §2 API, data model and event schema agreed |
| 2 | `user-svc` (Go) | Register/login/me work; RS256 JWT issued; unit tests pass; `/healthz` `/readyz` `/metrics` |
| 3 | `catalog-svc` (Node/TS) | Movies, shows, show detail endpoints; seed script loads sample data; tests pass |
| 4 | `payment-svc` (Python) | Approve/decline mock; idempotency proven by test (same key → same result, one row) |
| 5 | `booking-svc` (Go) | Seat map, holds (Redis `SET NX EX`), bookings with payment call, `booking.confirmed` published; tests for double hold, decline, retry |
| 6 | `notification-svc` (Python) | Consumes the event, sends to Mailpit / logs, manual ack, DLQ on repeated failure |
| 7 | `frontend` (React) | Browse → show → seat map → login → hold → pay → confirmation → my bookings |
| 8 | `tools/data-generator` | Generates N bookings through the API — done (#659553) |
| 9 | Local run | `docker compose up` starts all services + Postgres, MongoDB, Redis, RabbitMQ, Mailpit, Traefik gateway (file-provider routes mirroring the HTTPRoutes); full booking flow works in the browser — done (#659576) |

Also in Phase 1:
- [x] Dockerfiles per service (multi-stage, non-root, pinned tags) — committed after the first app-code commit (#659576)
- [x] BRD, WBS, Project Plan, Technical Specification v1 (drafts for Checkpoint 1; now `docs/01-brd.md` … `docs/04-technical-specification.md`)
- [ ] Redmine plan: Epic per week → Stories → Tasks ≤ 8 h, with dates and estimates — written in `docs/redmine-plan.md` (v1.1, re-planned 7 Dec to the 24 Dec freeze); W2–W5 tickets still to be created in Redmine (#659867, carried over to 7 Dec)
- [ ] Spike: real bookings made by `tools/data-generator` against the local app → CSV exported from the local Postgres (`etl_reader`) → Databricks volume → trivial job run (proves the data path; the S3 step is added in Phase 2 with the data-raw bucket)
- [ ] Evidence page in Redmine before the checkpoint
- [x] Documents moved to the guideline names (`docs/01-brd.md` … `docs/04-technical-specification.md`, `docs/diagrams/`, `docs/redmine-plan.md`, `docs/adr/0001-*.md`), links updated (#661220, brought forward from 14 Dec)

## Phase 2 — Platform live (Mon 7 – Fri 11 Dec) → Checkpoint 2

- [ ] `infra/bootstrap/install-k3s.sh` (shared, idempotent): Traefik `HelmChartConfig` with Gateway API provider; Gateway API CRDs present; PROD: `matinee-tls` self-signed Secret + HTTP → HTTPS redirect
- [ ] `infra/dev-vm/Vagrantfile` (Ubuntu 24.04, 4 vCPU, 10 GiB, `192.168.56.10`); VirtualBox speed checked
- [ ] Data store StatefulSets (Postgres with init for databases/logins — each login owns its database so its service can create its tables, ADR-035; MongoDB, Redis, RabbitMQ) in `deploy/platform`
- [ ] `matinee-gateway` Gateway + DEV admin HTTPRoutes in `deploy/platform/gateway`
- [ ] Kustomize base + overlays for every service (incl. HTTPRoute for exposed services); services running in DEV
- [ ] Terraform `state-bootstrap` (state bucket + data-raw bucket, moved from W1; then `aws s3 cp` of the W1 CSV completes the data path) + `prod`: VPC, subnet, IGW, routes, S3 endpoint, SG, IAM roles with the boundary (+ `sts:AssumeRole` check, ADR-031), EC2 with user-data, EBS, ECR repos, SSM parameters (SNS topic and start/stop schedule move to Phase 3, backup bucket to Phase 4; server stopped by hand until then)
- [ ] Argo CD (trimmed) installed in DEV and PROD; app-of-apps roots in `deploy/argocd/{dev,prod}`
- [ ] Secrets: External Secrets + SSM in PROD; Sealed Secrets in DEV
- [ ] Jenkins on the DEV VM (Compose + JCasC); builds all images and pushes to ECR
- [ ] App running in PROD at `https://<public-ip>/`
- [ ] Rebuild demo: `vagrant destroy/up` and `terraform destroy/apply` both return a working platform
- [ ] Memory measured on PROD against ARCHITECTURE.md §9

## Phase 3 — Safe changes, visible health (Mon 14 – Fri 18 Dec, no work Wed 16) → Checkpoint 3

- [ ] Shared Jenkins service pipeline: change detection → lint → unit → gitleaks → Semgrep → build → Trivy → push → commit dev tag → wait → smoke test → approval → commit prod tag
- [ ] Argo Rollouts canary with Prometheus analysis, traffic split by HTTPRoute weights (Gateway API plugin, pinned); Argo CD `ignoreDifferences` on route weights; automatic rollback demonstrated with a deliberately bad release
- [ ] kube-prometheus-stack (trimmed, no Grafana) in both clusters, Alertmanager → SNS (PROD) / Mailpit (DEV); Grafana on the laptop (`deploy/grafana/`, ADR-044) with dashboards per service, PROD datasource through an SSM port forward
- [ ] Fluent Bit → CloudWatch Logs (7 days)
- [ ] SNS topic (Terraform) for Alertmanager and CloudWatch alarms
- [ ] SLOs and burn-rate alerts (Sloth); CloudWatch status-check alarm with auto-recover; EventBridge Scheduler start/stop (Terraform)
- [ ] `data-export` CronJob + Databricks bundle deployed; **daily runs start** (several days of history needed by Checkpoint 4)

## Phase 4 — Ready for handover and final freeze (Mon 21 – Thu 24 Dec, 17:00) → Checkpoint 4

- [ ] Backup bucket (Terraform, 14-day lifecycle); backup CronJobs (pg_dump, mongodump → S3), EBS snapshot schedule + prune Lambda
- [ ] Restore drill (single database) and full rebuild drill; RTO/RPO measured
- [ ] Failure tests: pod kill, Postgres kill, notification down (queue holds), RabbitMQ kill, instance reboot, bad release
- [ ] Security hardening: default-deny NetworkPolicies, PSS `restricted`, IAM review, Trivy report, no secrets in repo history
- [ ] Data proofs: failed check → email; same-day re-run → no duplicates; backfill; rebuild silver/gold from raw
- [ ] Cost report from Cost Explorer (current + monthly)
- [ ] Operations Runbook, Recovery Plan and Test Report, Cost Report, final Technical Specification, decision records complete
- [ ] Re-check every must-have in PROD (fixes only, no features)
- [ ] Final freeze by 17:00: tag `v1.0.0`; release declaration (versions in PROD, measured results, cost, known issues); ≤ 8 slides on Redmine
- [ ] Server stopped before 25 Dec

## Phase 5 — Presentation and handover (Mon 28 or Tue 29 Dec)

- [ ] Presentation: problem, what/why, results; live app, change to PROD, health + alert, one recovery; start destroy live
- [ ] Same day: proof nothing billable remains; reflection; close tickets; time logs complete

---

## Open items

| Item | Needed by | Status |
|---|---|---|
| Trainee ID | Phase 1 spike | Done: `30246` |
| AWS region (ADR-032) | Phase 1 spike | Done: `us-east-1` |
| Two EBS volumes allowed within 30 GB? (ADR-033) | Phase 2 | Ask trainer |
| Boundary allows `sts:AssumeRole` between own roles, EventBridge Scheduler role, SNS email subscription (ADR-031) | Phase 1 spike | To test |
| Exact image/tool versions | Phase 1 | Pin when first used; record in Technical Specification |
| Assigned VPC CIDR | Phase 2 | Check AWS access details |
| k3s Traefik version supports Gateway API standard channel; CRDs bundled or installed separately (ADR-034) | Phase 2 | To check on first k3s install |
| `prom-client` is marked deprecated on npm in favour of `@prometheus-io/client` (0.16.x, new in Aug 2026). Keep or switch for catalog-svc? | Phase 1 | Decide; kept `prom-client` 15.1.3 for now |
| Starlette warns that `httpx` for `TestClient` is deprecated in favour of `httpx2` (payment-svc tests, warning only) | Phase 1 | Decide; kept `httpx` 0.29.0 for now |
| Python transitive dependencies are not locked (only direct deps pinned in `pyproject.toml`) | Phase 1 (Dockerfiles) | Done (#659576, ADR-042): `constraints.txt` per service from `pip freeze` in the runtime image, used by the Dockerfile |
| RabbitMQ drops `booking.confirmed` events published before `notification.booking-confirmed` exists (queue is created by notification-svc's first connect; ADR-040) | Phase 2 (RabbitMQ StatefulSet) | Done for compose (#659576, ADR-043): `deploy/platform/rabbitmq/definitions.json` imported through the management API by a one-shot step before booking-svc starts (`load_definitions` would skip the default user). Phase 2: same file + import as a Job/init container |
| booking-svc lets a user **hold a seat that is already BOOKED** (`POST /holds` only checks Redis, not `booking_seats`): found by the frontend walkthrough. No double booking (the later booking gets `409 SEAT_TAKEN` from `UNIQUE` before any payment), and the UI disables booked seats, but §2.4 implies `409 SEAT_TAKEN` at hold time | Phase 1 | Done (#659341): `POST /holds` checks `booking_seats` before `SET NX` → `409 SEAT_TAKEN` naming the seats, no Redis keys written; `UNIQUE` stays the final guard |
| pika 1.5.0 marks `BlockingConnection` deprecated (removal in pika 2.0, not released); notification-svc tests show the `DeprecationWarning` | Before pika 2.0 | Kept `BlockingConnection` (pinned 1.5.0); revisit if pika 2.0 ships before the release |
| t3a is a burstable instance: in "unlimited" credit mode a busy CPU costs extra money | Phase 2 (Terraform `prod`) | To do: set `credit_specification { cpu_credits = "standard" }` on the EC2 instance (throttles instead of charging) |
| data-generator CronJob schedule | Phase 2 (CronJob manifest) | Planned: `schedule: "*/30 9-17 * * 1-5"`, `timeZone: Asia/Dhaka`, `BOOKINGS=5` (~95 bookings/day, last run before the 17:30 export), `concurrencyPolicy: Forbid`, `successfulJobsHistoryLimit: 1`, `failedJobsHistoryLimit: 3`. Small runs all day so canary analysis and dashboards always have traffic |
| Traefik version: compose uses `traefik:v3.8.0`; ADR-034 wants the same version as the k3s-bundled Traefik | Phase 2 (k3s install) | To do: pin the k3s version, then align the compose image to its Traefik |
| Compose files reused in Kubernetes: `deploy/platform/postgres/init-databases.sh`, `mongo/init-catalog-user.js`, `rabbitmq/{rabbitmq.conf,definitions.json,import-definitions.sh}` | Phase 2 (data store StatefulSets) | To do: mount as ConfigMaps; run the RabbitMQ import before booking-svc (ADR-043) |

---

## Status log

| Date | Done | Next |
|---|---|---|
| 2026-12-02 | Architecture, decisions and build plan written | Kickoff items; start `user-svc` |
| 2026-12-02 | Gateway decided: Traefik + Gateway API (ADR-034); ADR-017 and ADR-027 updated | Kickoff items; skeleton services |
| 2026-12-02 | Trainee ID `30246` filled into all names | Kickoff items; skeleton services |
| 2026-12-02 | Python switched to 3.14 (laptop = image version) | Kickoff items; skeleton services |
| 2026-12-02 | Skeletons for all six services (#659273): `/healthz`, `/readyz`, `/metrics`, JSON request logs, `X-Request-ID`, env config, graceful shutdown, one test each, linters; root `.gitignore`. All tests and linters pass. Versions: Go 1.27.4, client_golang 1.25.0, Fastify 5.12.8, prom-client 15.1.3, TypeScript 6.0.3, Vitest 5.1.2, ESLint 10.16.0, FastAPI 0.165.0, uvicorn 0.55.0, prometheus-client 0.26.0, pytest 9.2.0, ruff 0.17.6, React 19.3.1, Vite 8.4.1 | Engineer commits skeleton (tick Phase 0 box); start `user-svc` |
| 2026-12-02 | `user-svc` (#659305): register / login / me, PostgreSQL via pgx pool, bcrypt, RS256 JWT (60 min), `/readyz` checks the database, schema-at-startup pattern (ADR-035, ARCHITECTURE.md §2.2). Unit tests with a fake store pass; `go vet` and `gofmt` clean. Versions: pgx 5.13.0, golang-jwt 5.4.0, x/crypto 0.59.0; dev Postgres image `postgres:18.7-alpine3.24`. End-to-end run against a real Postgres not done yet (Docker Desktop was not running) | Run the README end-to-end check; start `catalog-svc` |
| 2026-12-02 | `catalog-svc` (#659313): five public catalog endpoints (§2.4), `date` = Asia/Dhaka day with Fastify JSON-schema validation, show view with `movieTitle`, `layout`, `capacity`; MongoDB via official driver behind a repository interface; indexes at startup with the 2 s / 30 s retry; `/readyz` checks MongoDB; `npm run seed` with stable ids and upserts inside the service (ADR-036); no JWT in catalog-svc (ADR-037); `tools/seed` removed from §11. 34 tests pass (in-memory fake repository), ESLint + `tsc` clean; startup retry/exit checked without MongoDB. Versions: `mongodb` 7.9.1; dev image `mongo:8.0.38-noble`. End-to-end run against a real MongoDB not done yet (Docker Desktop was not running) | Run the catalog-svc README end-to-end check; start `payment-svc` |
| 2026-12-02 | `payment-svc` (#659326, PR #3): `POST /payments`, `GET /payments/{id}`, mock approve/decline, idempotency key. (Row added afterwards; that session did not write one — test results are in the PR) | Start `booking-svc` |
| 2026-12-02 | `booking-svc` (#659341): seat map (catalog layout + `booking_seats` + one Redis `MGET`); holds (`SET NX EX 300` per seat, all-or-nothing, Lua compare-and-delete release); bookings (PENDING + seats in one transaction, `UNIQUE(show_id, seat_id)`, payment with idempotency key = booking id, 2 s timeout + 1 retry; CONFIRMED / 402 / 503 / 409); own-only reads; RS256 verified with the public key only; transactional outbox + relay to RabbitMQ with publisher confirms and reconnect backoff (ADR-038); `/readyz` = PostgreSQL + Redis; metrics `booking_holds_total`, `bookings_total`, `booking_outbox_pending`. Unit tests (fakes, httptest), `go vet`, `gofmt` pass. Integration tests pass against local containers (20 concurrent holds → 1 winner; UNIQUE stops the second booking). README walkthrough run end to end with user-, catalog- and payment-svc: event seen in RabbitMQ; RabbitMQ stopped → booking still CONFIRMED, event sent after restart; no card numbers in logs. The walkthrough found that the exchange was only declared on the first publish, so fixed: the relay connects every tick. Versions: go-redis 9.24.1, amqp091-go 1.17.0, pgx 5.13.0, golang-jwt 5.4.0; dev images `redis:8.12.0-alpine3.23`, `rabbitmq:4.4.1-management-alpine` | Start `notification-svc` (declares and binds `notification.booking-confirmed` + DLQ, dedupes by `eventId`) |
| 2026-12-02 | Repo conventions (ADR-039): branch names `<type>/RM-<ticket>-<desc>` (ARCHITECTURE.md §12, CLAUDE.md, WORKFLOW.md); root `.gitattributes` forces LF for Go and shell files, because `gofmt -l` failed on Windows CRLF checkouts. Go files of user-svc and booking-svc rewritten with LF (no content change); `gofmt -l` clean in both. WORKFLOW.md: Docker/line-ending setup, run-together ports, PowerShell 5.1 gotchas, "run the walkthrough, don't just write it", stash/merge routine | Commit `.gitattributes` separately; start `notification-svc` |
| 2026-12-02 | `notification-svc` (#659415; first written here as #659272, which is the Story): pika `BlockingConnection` consumer on the main thread, health/metrics on a background thread; declares `matinee.events`, `matinee.dlx`, DLQ and the quorum queue `notification.booking-confirmed` (`x-delivery-limit` 5) at every connect; prefetch 1, manual ack; dedupe by `eventId` (in memory, 10 000); invalid → reject to DLQ; SMTP failure → 2 s wait + reject with requeue → DLQ after 6 attempts (`nack` does not count towards the limit since RabbitMQ 4.3, ADR-040); e-ticket by smtplib (Mailpit) or one log line when `SMTP_HOST` is unset; email masked in logs; reconnect backoff 1–30 s; `/readyz` = consuming; `notifications_total{result}`; graceful SIGTERM. New env var `NOTIFY_FROM`. 28 unit tests + 3 integration tests (local RabbitMQ) pass; ruff clean. README walkthrough run end to end with user-, catalog-, payment- and booking-svc: e-ticket in Mailpit; consumer stopped → 2 messages waited → both emails after restart; Mailpit stopped → 6 attempts → DLQ (`delivery_limit`); RabbitMQ restart → `/readyz` 503 then reconnect; SIGTERM mid-message → message finished and requeued, clean exit. booking-svc README: manual queue binding no longer recommended. Versions: pika 1.5.0; dev image `axllent/mailpit:v1.34.1` | Phase 2 RabbitMQ definitions file; start `frontend` |
| 2026-12-02 | `frontend` (#659441): movies, movie (Dhaka day picker, 7 days), seat map (1–6 seats, Refresh, login detour that keeps the picks), checkout (countdown, card, Pay, Cancel), confirmation, my bookings, login/register, header with `/me` name + logout. Plain hash routes, one api module (relative `/api/...`, `X-Request-ID` with a `getRandomValues` fallback for plain-HTTP DEV, Bearer, typed `ApiError`), error code → message/action with "quote this id", decline → same seats held again (booking-svc releases the hold), token in `sessionStorage` with auto-logout at expiry (ADR-041), Intl for Dhaka time and BDT, one CSS file (phone width). Vite dev proxy to 8081/8082/8084. 39 Vitest tests (node env, `renderToString`), ESLint + `tsc` clean, `vite build` OK. Walkthrough run from the terminal through the Vite proxy with all five services: booking confirmed + e-ticket in Mailpit; seats BOOKED; decline → re-hold → other card confirmed; hold expired after 305 s → `409 HOLD_EXPIRED`; catalog-svc stopped → `503` whose request id is in booking-svc's log. Found: booking-svc lets a booked seat be held (open item). Browser look-and-feel check still to do by the engineer | Engineer checks the walkthrough in the browser; fix the booked-seat hold in booking-svc; `tools/data-generator` |
| 2026-12-02 | booking-svc booked-seat hold fixed (#659341): `createHold` reads `booking_seats` (existing `BookedSeats`) before `SET NX`; any booked seat → `409 SEAT_TAKEN` "seats already booked: …", counted as `booking_holds_total{result="seat_taken"}`, nothing written to Redis; `UNIQUE(show_id, seat_id)` stays the final guard (comment in code). New unit test `TestCreateHoldBookedSeat` and integration test `TestIntegrationHoldBookedSeat` (needs both `TEST_*` vars). `go test ./...`, `go vet`, `gofmt -l` pass. Integration test not run in this session (the DB/Redis passwords were not in the shell); README walkthrough line added, not run. Seen once: `internal/payment` `TestPayRetriesTimeoutWithSameKey` failed on a timeout under parallel load, then passed 3/3 (unrelated, possibly flaky). Root `.gitignore`: mypy/coverage, logs, Terraform state/tfvars, Vagrant, kubeconfig, Databricks | Engineer runs the integration tests; `tools/data-generator` |
| 2026-12-02 | `tools/data-generator` (#659553): Python 3.14 CLI, standard library only (`urllib.request`, 10 s timeout, GET retried once, POST/DELETE never). Registers `NEW_USERS` (random `secrets` email on example.com + password in memory only), then `BOOKINGS` attempts: Dhaka day 0–6 → movie → bookable show (evening ×3) → 1–4 adjacent AVAILABLE seats → hold → pay / decline (`4000000000000002`) / abandon (`DELETE`); `SEAT_TAKEN` → re-read map, ≤ 3 retries; empty day → other day; no shows at all → stop, exit 1. `User-Agent: matinee-data-generator/0.1.0` + fresh `X-Request-ID` (ADR-026). JSON line per call and per attempt (email masked, card last 4 only), `summary` line; exit 1 when > half the attempts got 5xx / no answer. SIGTERM/SIGINT: stop after the current action, release an owned hold, summary. `SEED` = one RNG per attempt (`SEED:attempt-n`). 43 unit tests (FakeApi, local `http.server`) + 1 integration test pass; ruff clean. Walkthrough run against the running stack through the Vite proxy: 10 attempts → 9 confirmed + 1 abandoned, exit 0; 9 e-tickets in Mailpit matching the booking ids; seat maps show the BOOKED seats, abandoned seats free; same SEED → same shows/intents/counts/outcomes, other seats; booking-svc stopped → 5× `502` → exit 1; SIGINT mid-run → `stopped`, summary. No new ADR | Engineer checks the BOOKED seats in the browser; `docker compose` (row 9) |
| 2026-12-02 | Dockerfiles + local compose (#659576): one multi-stage Dockerfile + `.dockerignore` per component (Go → distroless static nonroot pinned by digest; catalog → `node:24.23.0-alpine3.24`; Python → `python:3.14.10-slim-trixie` + venv, uid 10001; frontend → `nginx-unprivileged:1.31.7-alpine3.24` with `nginx.conf`: `/healthz`, JSON log, SPA fallback, `/assets` cached, no proxy). Go `healthcheck` subcommand (+ tests); Python `constraints.txt` (ADR-042). Root `docker-compose.yml`: Postgres 18.7 with init (3 databases owned by their logins, `etl_reader` read-only), Mongo 8.0.38 with `catalog_svc` login + `catalog-seed` one-shot, Redis, RabbitMQ 4.4.1 + `rabbitmq-init` one-shot importing `definitions.json`, Mailpit, Traefik v3.8.0 gateway (file routes = HTTPRoutes), data-generator under profile `tools`; our containers `read_only`, `no-new-privileges`, `cap_drop: ALL`, non-root; only 127.0.0.1:8000/8025/15672 published; passwords in git-ignored `.env`, JWT keys as compose secrets (`scripts/new-local-secrets.ps1`) (ADR-043). Verified: `go test`/`gofmt`/`go vet` pass in both Go services; all 7 images build; all 12 containers healthy, one-shots exit 0; through http://localhost:8000: register/login/me, hold 201, book 201 CONFIRMED, seats BOOKED, decline 402, no token 401, `/payments` not routed; with notification-svc stopped the event waited in the quorum queue, e-ticket in Mailpit after restart; DB isolation checked (`user_svc` ✗ bookings, `etl_reader` SELECT only, `catalog_svc` ✗ admin); every app container non-root and write to `/` refused; data-generator 20 attempts → 17 confirmed + 3 abandoned, exit 0, 17 e-tickets. Memory (docker stats): **532 MiB** for 12 containers (mongo 206, rabbitmq 99, payment 59). Found: `load_definitions` stops RabbitMQ creating the default user → API import instead; healthcheck as root created `.erlang.cookie` as root → broker runs as `rabbitmq`. Browser check by the engineer (no browser tool in the session) | Engineer checks the flow in the browser at http://localhost:8000; Phase 2 (k3s, StatefulSets reuse `deploy/platform/*`) |
| 2026-12-03 | Root README rewritten for people: what the app is, plain run steps, a table of the services, a short security and memory summary. The per-image table moved out (docker-compose.yml is the list). The port-conflict note was removed because it only applied to this laptop's leftover containers. Docs only, no code changed | Same as above |
| 2026-12-03 | Checkpoint 1 documents in `docs/deliverables/`: `BRD.md` (goals, scope, 10 must-haves with acceptance and checkpoint), `WBS.md` (12 work packages → week), `PROJECT_PLAN.md` (milestones, Gantt, proof per must-have, tool choices, risks, cost, standards), `TECH_SPEC_v1.md` (initial DEV/PROD design, no local-run section), `REDMINE_PLAN.md` (Epics W1–W5, Stories, Tasks with dates, estimates and Goal / Approach / Done when, existing W1 ticket ids kept). No new decision; docs only | Engineer creates the Redmine tickets and the evidence page; AWS and Databricks spikes (4 Dec) |
| 2026-12-03 | Client documents moved to a root `deliverables/` folder (BRD, WBS, PROJECT_PLAN, TECH_SPEC_v1; later runbooks, recovery plan, cost report). `docs/` keeps the engineering notes, and the Redmine source is now `docs/REDMINE_PLAN.md`. Updated ARCHITECTURE.md §11, README (also says openly how Claude Code is used) and CLAUDE.md. W1 spike trimmed: Terraform creates only the state and data-raw buckets on 4 Dec, and the data path is tested in full (local export → S3 → volume → job). The first IAM role, the boundary and the AssumeRole check move to the W2 server/IAM task (9 Dec) | AWS access, Terraform buckets, Databricks path (4 Dec) |
| 2026-12-04 | `REDMINE_PLAN.md` moved from `docs/` to `deliverables/`, next to the other plan documents; links, CLAUDE.md and ARCHITECTURE.md §11 updated | Same as above |
| 2026-12-04 | Redmine plan: Epic 1 › Story 3 › Task 3 renamed "Write the Technical Specification v1 and draw the architecture diagram v1" (3 h, editable `deliverables/architecture-v1.drawio.svg` embedded in the spec); Epic 1 dates aligned with Redmine (04 Dec). WBS 1.4 and ARCHITECTURE.md §11 mention the diagram. Diagram itself still to do (engineer sends a style sample) | Push the documents task by task; architecture diagram v1 |
| 2026-12-04 | Architecture diagram v1, minimal style after the engineer's review: product and AWS logos with short names only, DEV / AWS PROD / Databricks zones, coloured flows (customer traffic, CI/CD steps 1–6, image pull, monitoring, secrets, backups and data) and a legend; explanations are given verbally. Written as `deliverables/architecture-v1.drawio`; the engineer exports it to `architecture-v1.drawio.svg` (embedded in TECH_SPEC_v1 §1) | Export the SVG; push the documents task by task |
| 2026-12-04 | AWS CLI configured; region `us-east-1` chosen (ADR-032 Accepted). `<region>` placeholders replaced in ARCHITECTURE.md, TECH_SPEC_v1, the diagram and the Redmine plan | Terraform: state bucket (bootstrap) and data-raw bucket (prod stack); Databricks path test |
| 2026-12-04 | Terraform postponed to W2: the engineer learns it first so every line can be explained. The state and data-raw buckets move to Epic 2 › Story 2 › Task 1 (now 4 h); the draft `infra/terraform` was deleted unapplied. Redmine plan Epic 1 › Story 4: Task 2 is now "Generate real booking data with the app and export it to CSV", Task 3 "Create the Databricks account and load the CSV into a volume and a table" (no S3 step until W2). No AWS resource created | Run the app, generate bookings, export the CSV; Databricks account, volume and job |
| 2026-12-04 | Architecture diagram v1, round 3: DEV VM (left) and PROD on AWS (right) drawn with the same service block (Traefik → frontend, user, catalog, booking; booking → catalog, payment; booking → RabbitMQ → notification; payment shows Python + FastAPI); a DEV user (matinee.local) and PROD customers (HTTPS → IGW); data path export → S3 raw + Databricks volume → job → dashboard. Decision ADR-044: Grafana moves to the laptop (WSL, Docker), Prometheus + Alertmanager stay in each cluster (canary analysis and alerts need them); PROD monitoring budget 700 → ~550 MiB. ARCHITECTURE.md, TECH_SPEC_v1, Redmine plan (W3 monitoring task), PROJECT_PLAN risk row updated | Engineer exports `architecture-v1.drawio.svg`; push #659866 |
| 2026-12-04 | Diagram exported by the engineer as `deliverables/architecture-v1.png` (embedded in TECH_SPEC_v1 §1); `architecture-v1.drawio` kept as the editable source instead of an SVG. Commit message rule changed to `refs #<ticket> <summary>` (reference first, no `<type>(<scope>):`), ADR-045; CLAUDE.md, ARCHITECTURE.md §4/§12, WORKFLOW.md, PROJECT_PLAN updated | Push #659866 |
| 2026-12-07 | Re-plan to the schedule change of 4 Dec (CP4 + final freeze Thu 24 Dec 17:00, presentation Mon 28 / Tue 29 Dec, 19 working days) after the Checkpoint 1 review. `REDMINE_PLAN.md` v1.1: W1 ids added, open W1 tickets (#659862, #659867, #659870, #659871) carried over to 7–8 Dec, old W5 Story 1 → W4 Story 5 (re-check, tag `v1.0.0`, release declaration by 24 Dec 17:00), W5 = presentation day only (present + live destroy, clean-up proof), no ticket for the slides or for the restart/rehearsal (engineer's choice), SNS → W3 alerts, start/stop schedule → W3 watchdog task, backup bucket → W4 backups, new W3 Story 5 (move documents to guideline names, 14 Dec). `WBS.md` v1.1 now mirrors Redmine (Epic → Story → Task, estimate per task, 55 tasks, 113.08 h; W1 estimates read from Redmine; every working day planned at 8 h of task estimates, Argo CD split into DEV and PROD tasks). `PROJECT_PLAN.md` v1.1 (milestones, Gantt, capacity, risks), BRD dates, ARCHITECTURE.md and CLAUDE.md dates. No code, no new decision | Engineer creates the W2–W5 tickets and the CP1 evidence page; fresh-clone walkthrough; Databricks job; k3s install script |
| 2026-12-07 | Epic 2 created in Redmine through the REST API (script kept outside the repo, dry run first): Epic #661142, Stories #661143, #661147, #661151, Tasks #661144–#661146, #661148–#661150, #661152–#661156; estimates on Tasks only (38 h), parents total from children; read back and checked. Ids written into `REDMINE_PLAN.md` and `WBS.md` | Epics 3–5 the same way; update the W1 carry-over tickets |
| 2026-12-07 | Epics 3–5 created in Redmine through the REST API after a dry run: W3 #661166 (#661167–#661183), W4 #661184 (#661185–#661202), W5 #661203 (#661204, #661206, #661207); 41 tickets, Task estimates 32 h + 32 h + 3 h, parents total from children; read back and checked (assignee, estimates only on Tasks, epic totals). All 78 plan headings and WBS rows now carry their Redmine id | Fix W1 in Redmine: clear the own estimates on Stories #659863 and #659868; new dates and descriptions on #659862, #659867, #659870, #659871; CP1 evidence page |
| 2026-12-07 | W1 tickets aligned in Redmine through the API (dry run first): own estimates removed from Stories #659863 and #659868 (Epic W1 now 8.08 h, the WBS figure); #659862, #659867, #659870, #659871 stay in W1 with due date 7 Dec, the plan descriptions and a re-plan note (#659862 renamed "…from a fresh clone…"); start dates, status, spent time and custom fields untouched. Plan dates of #659862 and #659867 set to 04 → 07 Dec to match Redmine | Carry-over work: fresh-clone walkthrough, data test, CP1 evidence page; then #661144 k3s script |
| 2026-12-07 | Documents moved to the Documentation Guideline names with `git mv` (history kept): `deliverables/` → `docs/01-brd.md`, `02-wbs.md`, `03-project-plan.md`, `04-technical-specification.md`, `redmine-plan.md`, `docs/diagrams/`; `docs/DECISIONS.md` split into `docs/adr/0001-…0045-….md` with `docs/adr/README.md` as index (bodies unchanged, checked by script). All links updated and checked. Redmine: new Task #661220 under W1 Story #659863 (7 Dec, 1 h); DEV VM #661145 3 → 2 h, monitoring #661173 3 → 4 h, so 7 and 14 Dec stay at 8 h. Old #661183 / Story #661182 could not be deleted (trainee role has no delete permission) | Ask a Redmine admin to delete #661183 and #661182; carry-over work; #661144 k3s script |

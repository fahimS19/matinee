# Matinee — Working with Claude Code (personal guide)

How to build each service with Claude Code, from the skeleton to a merged service. One service = one Redmine task = one branch = one Claude session = one PR.

---

## 0. One-time setup (before the first session)

Required versions match the container images: **Go** (current stable), **Node.js 24**, **Python 3.14**. Git, Docker, VS Code and Claude Code are also needed.

```powershell
winget install GoLang.Go
```

Close and reopen VS Code (PATH changes), then check:
```powershell
go version; node -v; py -3.14 --version
```

Also before the first commit: create the Redmine tasks, because every branch and commit needs a ticket number.

Docker Desktop must be running for every session that touches a data store. The services' READMEs and integration tests start their PostgreSQL, MongoDB, Redis and RabbitMQ containers with `docker run`.

Line endings: the root `.gitattributes` forces LF for Go and shell files (ADR-039). If `gofmt -l .` ever lists *every* file, the cause is line endings, not formatting. Run `gofmt -w .` in that service once; `git diff` should then show no content change.

---

## 1. The loop for every service

| Step | You do | What happens |
|---|---|---|
| 1 | `git switch main`, `git pull`, `git switch -c feature/RM-<ticket>-<desc>` | Fresh branch from up-to-date main (names: ADR-039) |
| 2 | In VS Code terminal at `matinee/`: `claude` | Session starts; CLAUDE.md is loaded automatically |
| 3 | Press **Shift+Tab** until the footer shows **⏸ plan mode on** | Claude may read files and run read-only commands, but cannot edit |
| 4 | Paste the service prompt | Claude reads the docs, may ask you questions, then shows a **plan** |
| 5 | Read the plan (checklist below) | Menu: approve, or keep planning |
| 6 | Approve with **auto-accept edits** | Claude writes files without asking each time; **shell commands still ask** |
| 7 | Answer command prompts | Allow `go`, `npm`, `py`, `pytest`, `ruff` and `docker` commands; choose "don't ask again" for those in this project. Say **No** to anything that deletes outside the project or touches git history |
| 8 | Claude finishes | It runs tests + linter, updates docs, suggests a commit message (CLAUDE.md "After every change") |
| 9 | Send the closing prompt (§5) | Confirms docs and tests |
| 10 | **Test it yourself** (§4) | You see it work with your own eyes |
| 11 | **Understand it** (§6) | You can explain every line in Q&A |
| 12 | Commit, push, PR, merge (§7) | You do this, never Claude |
| 13 | `/clear` or exit | Next service starts with a clean context |

**Plan-mode review checklist.** Before approving, check:
- Files are only under `services/<name>/` (plus docs). No Dockerfile/K8s/Terraform in the skeleton.
- Endpoints, paths and names match ARCHITECTURE.md §2.4 / §2.5 exactly.
- Libraries are the ones in §2.1; nothing surprising (ORMs, frameworks, extra tools).
- Tests are listed, including integration tests that are skipped unless a `TEST_*` variable is set.
- For a service that calls others: the plan says how to run it **together** with them (ports, containers) and shows a walkthrough.
- If something's wrong, choose **keep planning** and type the correction, e.g. "Don't use an ORM, plain pgx queries."

**Useful keys/commands inside Claude Code:**
- `Esc`: stop Claude mid-step. `Esc Esc`: rewind to an earlier message.
- `/clear`: wipe the conversation (CLAUDE.md is reloaded).
- `/context`: see how full the context is. `/compact`: shrink it.
- `@docs/ARCHITECTURE.md`: force-attach a file to your prompt.
- `!git status`: run a shell command yourself without leaving Claude.

---

## 2. Session 1 — Skeleton (first application-code commit)

Branch: `feature/RM-<ticket>-service-skeletons`

```text
Task: create the skeleton for all six services (Redmine #<ticket>). This will be the first application-code commit.

Read first: CLAUDE.md, docs/ARCHITECTURE.md §2.1, §2.2 and §11, docs/DECISIONS.md ADR-002 and ADR-003.

For each of services/user-svc, catalog-svc, booking-svc, payment-svc, notification-svc:
- Project files for its stack from §2.1 (Go: one go.mod per service; Node: package.json + tsconfig; Python: pyproject.toml with a .venv made by `py -3.14 -m venv`). Pin dependency versions.
- An entry point that reads config only from env vars (§2.2) and listens on PORT (default 8080) with:
  - GET /healthz → 200 {"status":"ok"}
  - GET /readyz → 200 for now (real dependency checks come when the service gets its data store)
  - GET /metrics → Prometheus format with http_requests_total and http_request_duration_seconds labelled method, route, status
- JSON logs, one line per request, with X-Request-ID (generate if missing, echo it in the response).
- Graceful shutdown on SIGTERM/SIGINT, max 20 s.
- One unit test for /healthz.
- Lint setup: gofmt + go vet (Go), eslint + tsc (Node), ruff (Python).
- README.md: purpose, endpoints so far, env vars, how to run and test in PowerShell.
- .env.example with sample values only.

Specifics:
- notification-svc is a worker: no business API, but it still runs a small HTTP server for /healthz, /readyz, /metrics.
- services/frontend: React + Vite + TypeScript, one placeholder page titled "Matinee", one Vitest test. No /healthz or /metrics in code (nginx serves /healthz later).
- The two Go services use the same folder layout.
- Root .gitignore for Go, Node, Python, editors, .env files and local key files.

Not in this task: business logic, database code, Dockerfiles, Kubernetes, Terraform, pipelines.
Ask me before adding any library not implied by §2.1.

Done when: every service's tests and linter pass and you show me the exact commands and their real output; docs updated per CLAUDE.md; you suggest the commit message.
```

**Check it yourself** (one Go and one Python example; the README of each service has its own commands):
```powershell
cd services/user-svc; go test ./...; go vet ./...
```
```powershell
go run .   # or the path the README gives; leave it running
```
In a second terminal:
```powershell
Invoke-RestMethod http://localhost:8080/healthz
```
```powershell
(Invoke-WebRequest http://localhost:8080/metrics).Content | Select-String http_requests_total
```
Then press **Ctrl+C** in the first terminal: you should see a JSON "shutting down" log line, not a crash. That's the graceful shutdown working.

Only one service can use port 8080 at a time on your laptop; stop one before starting the next (or set `$env:PORT=8081`).

---

## 3. Session 2 — user-svc

Branch: `feature/RM-<ticket>-user-svc`

```text
Task: implement user-svc (Redmine #<ticket>) on top of its skeleton.

Read first: CLAUDE.md, docs/ARCHITECTURE.md §2.2, §2.3, §2.4 (user-svc part), §2.5 (users database), docs/DECISIONS.md ADR-005 and ADR-008, services/user-svc/README.md.

Build:
- POST /api/users/register, POST /api/users/login, GET /api/users/me exactly as §2.4 says.
- PostgreSQL with pgx using DATABASE_URL; schema as §2.5. Propose in the plan how the table gets created.
- bcrypt for passwords; RS256 JWT as §2.3, private key read from JWT_PRIVATE_KEY_FILE, public key from JWT_PUBLIC_KEY_FILE.
- /readyz returns 503 when Postgres is unreachable.
- Errors in the §2.2 format (e.g. EMAIL_TAKEN, INVALID_CREDENTIALS).
- Unit tests: password hashing, token issue + verify, handlers with a fake store (unit tests need no real database).
- README: how to generate a dev RSA key pair into a git-ignored folder, and how to run against a temporary Postgres container started with `docker run`.

Done when: tests and linter pass with real output shown; you give me the PowerShell commands to register, log in and call /me against a running instance; docs updated per CLAUDE.md; commit message suggested.
```

**Check it yourself:**
1. Unit tests: `go test ./...` in `services/user-svc`.
2. Start a throwaway Postgres (the README will have the exact command; it looks like `docker run --rm -d --name pg-dev -e POSTGRES_PASSWORD=devonly -p 5432:5432 postgres:<pinned>`).
3. Run the service with the env vars from `.env.example`.
4. Use the PowerShell commands Claude gave: register → you get 201; register again with the same email → 409 `EMAIL_TAKEN`; login → you get a token; `/me` with `Authorization: Bearer <token>` → your user; `/me` without the token → 401.
5. Stop Postgres and call `/readyz` → 503. Start it again → 200.
6. `docker stop pg-dev` when you're done.

If any step fails: paste the exact error into Claude in the same session ("This failed: …"). Don't fix it by hand unless you understand why.

---

## 4. Testing: the three levels

| Level | Who | What it proves |
|---|---|---|
| Unit tests + linter | Claude runs them, **then you re-run them** | Logic is right; code is clean |
| Manual smoke test | You, with the commands Claude gives | The service really works over HTTP |
| Integration tests | Claude runs them against throwaway containers; you re-run them (`TEST_*` vars, see the service README) | Real PostgreSQL/Redis behaviour: concurrency, UNIQUE constraints, Lua scripts |
| Full flow | `docker compose up -d --build` at the repo root (README.md "Run locally"), then the browser at http://localhost:8000 and `docker compose --profile tools run --rm data-generator`. Later CI and DEV smoke tests | Services work together, built as the images that ship |

Never accept "tests pass" without seeing the real output. If Claude says it couldn't run something, that's a blocker, not a detail.

**Ask for the end-to-end walkthrough to actually be run, not just written.** In the booking-svc session, every unit and integration test passed, but running the README walkthrough showed the RabbitMQ exchange was only created on the first publish. That meant the first event was silently dropped. Only the real run caught it.

**Run locally = docker compose.** The whole app runs from the repo root with `docker compose` (README.md "Run locally"): `.\scripts\new-local-secrets.ps1` once, then `docker compose up -d --build`. Only 8000 (app), 8025 (Mailpit) and 15672 (RabbitMQ UI) are published. Stop the per-service containers below first if they are running: `docker stop matinee-mailpit matinee-rabbitmq` (same host ports 8025/15672; the others don't clash, but cost memory).

The table below is for **working on one service from source** (debugger, quick edits) with its own throwaway containers. Ports when several services run together on the laptop that way:

| Service | Port | Its containers (host port) |
|---|---|---|
| user-svc | 8081 | `matinee-users-pg` (5432) |
| catalog-svc | 8082 | `matinee-catalog-mongo` (27017) |
| payment-svc | 8083 | `matinee-payments-pg` (5433) |
| booking-svc | 8084 | `matinee-bookings-pg` (5434), `matinee-redis` (6379), `matinee-rabbitmq` (5672, UI 15672) |
| notification-svc | 8085 | `matinee-mailpit` (SMTP 1025, UI 8025); uses `matinee-rabbitmq` |

| frontend (dev server) | 5173 | —; proxies `/api/users`, `/api/catalog`, `/api/booking` to 8081 / 8082 / 8084 |
| data-generator | — (client, runs once) | —; `BASE_URL=http://localhost:5173` |

data-generator needs everything above running (it drives the same API the browser does). From `tools/data-generator`: `$env:BASE_URL = "http://localhost:5173"; .\.venv\Scripts\python.exe -m data_generator`. It prints one JSON line per action and a `summary` line, then exits (`0`, or `1` if more than half the attempts got 5xx / no answer). Its README has the walkthrough.

Each README's commands default to 8080; set `$env:PORT` first. Remove everything afterwards: `docker rm -f matinee-users-pg matinee-payments-pg matinee-bookings-pg matinee-catalog-mongo matinee-redis matinee-rabbitmq matinee-mailpit`.

**Windows PowerShell 5.1 gotchas** (these are in the READMEs, worth knowing):
- `Invoke-RestMethod` throws on 4xx/5xx. Use the `Call` / `Send-Payment` helper from the README, which prints the status and body either way.
- A JSON array from `Invoke-RestMethod` doesn't pipe element by element: use `$result.field`, not `$result | Select-Object -ExpandProperty field`.
- `Set-Content` / `Out-File` may write a BOM, and `gofmt` rejects Go files that start with one.

---

## 5. Closing prompt (every session)

```text
Before I commit: confirm the docs are updated per CLAUDE.md (ARCHITECTURE.md, the service README, BUILD_PLAN.md tick boxes and status log, DECISIONS.md if anything was decided), re-run this service's tests and linter and show the output, list every file you created or changed, and give me the commit message.
```

---

## 6. Understand the code (don't skip)

You must explain every line at the final presentation. After the tests pass, in the same session:

```text
Walk me through services/user-svc like I'm new to Go: start at main, follow one register request from the HTTP handler to the database and back. Explain each file in order, and why each library is used.
```

Then read the diff yourself in VS Code's Source Control panel. Ask about anything unclear.

---

## 7. Commit, push, PR (you do this)

```powershell
git status
```
```powershell
git add services/user-svc docs
```
```powershell
git commit -m "feat(user-svc): register, login and me endpoints with RS256 JWT refs #<ticket>"
```
```powershell
git push -u origin feature/RM-<ticket>-user-svc
```
Open the PR on GitHub, check the file list once more, merge it, then:
```powershell
git switch main; git pull
```

**For the skeleton only:** make two commits on the skeleton branch so the first one is pure application code:
1. `git add services .gitignore` → `feat(services): add skeletons for all six services refs #<ticket>`
2. `git add CLAUDE.md docs .claude/settings.json` → `docs: add architecture, decisions, build plan and workflow refs #<ticket>`

Never commit `.claude/settings.local.json`, `.env`, key files or `.venv`/`node_modules` (the `.gitignore` covers them; `git status` before `git add` is your last check).

A repo-wide change found during a service session (like `.gitattributes`) goes in its **own commit** on the same branch, before the service commit, e.g. `chore: force LF for Go and shell files refs #<ticket>`. That keeps the service diff readable.

Updating your branch with main: `git stash -u` (includes new files; git-ignored files such as `keys/` stay on disk), then `git switch main`, `git pull`, `git switch -`, `git merge main`, `git stash pop`. Re-run the tests afterwards.

---

## 8. Keeping services glued together

- **The docs are the glue.** Every session reads ARCHITECTURE.md; every session updates it. If a service changes a contract (endpoint, field, env var, event), ARCHITECTURE.md must change in the same PR.
- **Build in order:** user → catalog → payment → booking → notification → frontend → data-generator → compose. Each one only calls services that already exist.
- **Events have two sides:** the publisher (booking-svc) declares only the exchange; the consumer (notification-svc) declares its queue, binding and DLQ (ARCHITECTURE.md §2.5, ADR-038, ADR-040). Start notification-svc before booking; don't bind the queue by hand (a hand-made classic queue blocks notification-svc's quorum declaration).
- **Name the dependency in the prompt:** e.g. for booking-svc, "It calls catalog-svc `GET /api/catalog/shows/{showId}` and payment-svc `POST /payments` as defined in §2.4; read services/catalog-svc/README.md and services/payment-svc/README.md first."
- **One session per service; `/clear` between.** A long session drifts and forgets rules; a fresh one re-reads CLAUDE.md.
- **Next prompts follow the same shape:** Task, Read first (exact sections), Build (bullets from §2.4/§2.5), Done when.

---

## 9. Next session: Dockerfiles + local compose (BUILD_PLAN Phase 1 #9)

The app is complete (PRs #1–#8). This session packages it. Because this is the first DevOps file, it comes *after* the app-code commits, as the rules require.

```text
Task: Dockerfiles for every component and a root docker-compose.yml that runs the whole app locally (Redmine #<ticket>). BUILD_PLAN Phase 1 item 9 and "Dockerfiles per service".

Read first: CLAUDE.md, docs/ARCHITECTURE.md §2.1, §2.2 (Image, Port, health rows), §2.5, §3 (Gateway table: the routes compose must mirror), §7, §11, docs/DECISIONS.md (ADR-034, ADR-035, ADR-036, ADR-040), docs/BUILD_PLAN.md open items (RabbitMQ topology), docs/WORKFLOW.md, and every services/*/README.md and tools/data-generator/README.md.

Build:
- One Dockerfile per component (6 services, data-generator): multi-stage, pinned base images from §2.2 (never latest), non-root user, works with a read-only root filesystem (tmpfs only where needed), port 8080, .dockerignore each. Frontend: nginx-unprivileged serving the Vite build, SPA fallback, /healthz, no proxying (the gateway routes /api).
- docker-compose.yml at the repo root, pinned images, no Bitnami:
  - one Postgres with an init script: databases users, bookings, payments, one login per service owning its database (ADR-035), plus read-only etl_reader on bookings
  - MongoDB (+ the catalog seed as a one-shot service), Redis, RabbitMQ, Mailpit
  - RabbitMQ loads a definitions file that creates matinee.events, matinee.dlx, notification.booking-confirmed (quorum, same arguments as notification-svc) and its DLQ + bindings. This closes the BUILD_PLAN open item early; Phase 2 reuses the same file in Kubernetes.
  - Traefik as the local gateway, file-provider routes mirroring the HTTPRoutes (/ → frontend, /api/users, /api/catalog, /api/booking; payment and notification not exposed)
  - healthchecks + depends_on condition: service_healthy; read_only + no-new-privileges on our containers
  - data-generator under a compose profile (runs only when asked)
- Secrets: nothing in files. Passwords via a git-ignored .env (commit .env.example only); JWT key pair from a small script into the git-ignored keys/ folder, mounted read-only.
- Only the gateway (8000), Mailpit UI (8025) and RabbitMQ UI (15672) published, bound to 127.0.0.1.

Not in this task: Kubernetes, Jenkins, Terraform, image push.

Done when: docker compose build and up succeed; all containers healthy; the full flow works in the browser through http://localhost:8000; `docker compose --profile tools run data-generator` exits 0 and the e-tickets appear in Mailpit; Trivy-style basics checked (whoami = non-root, read-only root fs); memory of the whole stack measured with docker stats and written in the README; docs updated (WORKFLOW "run locally" now = compose; ARCHITECTURE §11; BUILD_PLAN; ADR if anything was decided); commit message suggested.
```

Check it yourself: `docker compose up -d` → `docker compose ps` (all healthy) → book in the browser → `docker stats --no-stream` (this number feeds the EC2 memory budget in ARCHITECTURE §9).

Done (#659576): see the BUILD_PLAN status log and README.md "Run locally" (532 MiB measured). Lesson from the run: `load_definitions` made RabbitMQ skip creating its login, which only showed up when the stack actually started (ADR-043).

After compose, Phase 2 (platform) starts. Build those prompts the same way from the BUILD_PLAN Phase 2 checklist, one checklist line or a small group of lines per session.

---

## 10. Running a new planning chat (when you need advice, not code)

Start it in this folder and open with:

```text
Read CLAUDE.md, docs/ARCHITECTURE.md, docs/DECISIONS.md, docs/BUILD_PLAN.md (Open items + Status log) and docs/WORKFLOW.md, and the handbook files I attach. Tell me where we are, anything in the docs that contradicts the handbook, and give me the prompt for the next session in the format of WORKFLOW.md §9.
```

The docs are the memory: if something was decided in a chat, it is lost unless it ends up in one of these files.

---

## 11. Working away from the main PC

- **Unit tests and reading code** need little memory: clone, install, run the tests (each README says how). Fine on a small laptop.
- **The full stack** (all containers) needs ~3–4 GB free. Do it on the main PC.
- **Don't use the BJIT AWS account as a test machine.** The AWS guideline says everything is created from infrastructure code, never by hand in the console, and every hour counts against the budget. The first EC2 instance should be the one Terraform creates in Phase 2.
- A free alternative for a full run away from home: GitHub Codespaces (Docker is included); stop it when done.

---

## 12. Daily start, full check, debugging (docker compose)

### Start of the day
```powershell
git switch main; git pull
```
```powershell
docker compose up -d --build
```
```powershell
docker compose ps -a
```
Expected: 12 containers `Up (healthy)`, and `rabbitmq-init` + `catalog-seed` `Exited (0)` (one-shots: they do their job and stop). First time on a new machine: run `.\scripts\new-local-secrets.ps1` before `up`. The old per-service containers (`matinee-users-pg`, `matinee-rabbitmq`, …) must be stopped (`docker stop <name>`): they use the same host ports.

End of the day: `docker compose stop` (keeps data). `docker compose down` removes containers, keeps volumes. **`docker compose down -v` deletes all data** (databases, queues): use it only to start clean.

### Full check: is the app doing what it should?

Go top to bottom; each level assumes the one above passed.

| # | Check | How | Expected |
|---|---|---|---|
| 1 | Containers | `docker compose ps -a` | all healthy, one-shots `Exited (0)` |
| 2 | Gateway routes | `curl.exe -s -o NUL -w "%{http_code}" http://localhost:8000/api/catalog/movies` | `200`; `/api/users/me` → `401` (no token); `POST /api/payments` → not payment-svc (payment is internal) |
| 3 | Happy path (browser, http://localhost:8000) | register → login → movie → show → 2 seats → hold → pay `4111111111111111` → confirmation → My bookings | booking `CONFIRMED` |
| 4 | Side effects | Mailpit http://localhost:8025; RabbitMQ http://localhost:15672 → Queues | e-ticket with the right seats/time/amount; `notification.booking-confirmed` 0 ready, DLQ 0 |
| 5 | Other users see it | same show in an incognito window | those seats `BOOKED` |
| 6 | Business errors | card `4000000000000002`; two windows holding the same seat; wait 5 min on checkout | declined message; `SEAT_TAKEN`; `HOLD_EXPIRED` |
| 7 | Failure: queue holds | `docker compose stop notification-svc` → book → RabbitMQ shows 1 ready → `docker compose start notification-svc` | message drains, e-ticket arrives |
| 8 | Failure: dependency down | `docker compose stop payment-svc` → pay | clean "try again" with a request id, seats still held/free, no half booking; `start` again → works |
| 9 | Restart survives | `docker compose restart postgres` | services reconnect by themselves (`ps` healthy again), old bookings still there |
| 10 | Generated traffic | `docker compose --profile tools run --rm data-generator` | `summary` line, exit 0; CONFIRMED count = new e-tickets in Mailpit = new rows below |
| 11 | Data | `docker compose exec postgres psql -U postgres -d bookings -c "select status, count(*) from bookings group by 1"` | counts match what you did |

Levels 7–9 are the failure tests BUILD_PLAN Phase 4 asks for; screenshot them for the evidence page.

### Debugging: the same five steps every time

1. **Which container?** `docker compose ps -a`: look for `unhealthy`, `Restarting`, or `Exited (1)`.
2. **Its logs:** `docker compose logs --tail 50 booking-svc` (`-f` to follow). JSON lines: read `level`, `msg`, `error`.
3. **Why unhealthy?** `docker inspect --format "{{json .State.Health}}" matinee-booking-svc-1` shows the last healthcheck outputs. `/readyz` checks dependencies, so unhealthy usually means "my database/Redis/RabbitMQ isn't reachable".
4. **Follow one request:** every error on screen shows a request id. `docker compose logs booking-svc gateway | Select-String <id>` shows its path through the gateway and the service.
5. **Look from inside the network:** the Go images have no shell, so ask from a neighbour that has `wget`:
   `docker compose exec catalog-svc wget -qO- http://booking-svc:8080/readyz`
   Databases: `docker compose exec postgres psql -U postgres -d bookings`.

After a code change: `docker compose up -d --build booking-svc` (rebuilds and restarts only that one).

### Common problems

| Symptom | Cause | Fix |
|---|---|---|
| `port is already allocated` | old per-service containers or a dev server still running | `docker ps`, stop the one on that port |
| `required variable ... set in .env` | no `.env` | `.\scripts\new-local-secrets.ps1` |
| `password authentication failed` after changing `.env` | init scripts run only on an **empty** volume; the old passwords are still in the database | `docker compose down -v` then `up` (deletes local data) |
| `/bin/sh^M` or `not found` in an init script | CRLF line endings | `.gitattributes` forces LF for `*.sh`; re-checkout the file |
| notification-svc `PRECONDITION_FAILED` | queue arguments differ from `definitions.json` | keep both identical; `down -v` to recreate the queue |
| containers killed (`Exited (137)`), Docker slow | Docker Desktop out of memory | close other apps; the stack needs ~0.6–1 GB, Docker Desktop itself more |
| page loads but `/api/...` returns HTML | that path has no gateway route, so the frontend's SPA fallback answered | check `deploy/compose/traefik-routes.yml` |

When asking Claude for help, paste the `ps -a` output and the last 30 log lines of the failing container, not "it doesn't work".

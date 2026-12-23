# Matinee — Redmine Plan

Version 1.1, Mon 7 Dec 2026 (v1.0: Checkpoint 1, Fri 4 Dec). Project `YSD_B6_DevOps_Final_Project_trainee-30246`. One Epic per week, Stories = results the client can see, Tasks = one day or less. The same tree, with estimates but without dates and descriptions, is the [WBS](02-wbs.md).

## What changed in v1.1

The schedule was changed on Fri 4 Dec: Checkpoint 4 **and** the final freeze are both on **Thu 24 Dec, 17:00**, and the presentations are on **Mon 28 or Tue 29 Dec**. That leaves 19 working days instead of 20.

| Change | Why |
|---|---|
| The old W5 Story 1 (fixes, tag, release declaration) moves into W4 as **Story 5**, which ends 24 Dec 17:00 | Final freeze moved from 29 to 24 Dec |
| W5 shrinks to the presentation day (28 or 29 Dec): present, destroy, clean-up proof, reflection | No project work after the presentation |
| W1 tickets that were still open on 4 Dec are **carried over** with new dates (7 Dec). They stay in Epic W1, which now ends on 7 Dec | Reported honestly instead of being moved to W2 |
| Epic 2 › Story 2 › Task 3 keeps only ECR and SSM. The SNS topic moves to Epic 3 › Story 3 › Task 1, the start/stop schedule to Epic 3 › Story 3 › Task 3 and the backup bucket to Epic 4 › Story 1 › Task 1 | Makes room in W2 for the W1 carry-over. Each item now lands with the first task that uses it (alerts, cost, backups) |
| Every working day is planned at **8 h of task estimates** (see Daily load). Some W2–W4 estimates were trimmed, and the Argo CD task is split into a DEV and a PROD task | One engineer with an 8-hour slot per day; 13 working days left before the freeze |
| New Epic 1 › Story 3 › Task 5 on 7 Dec: move the documents to the guideline file names (`docs/01-brd.md` …, `docs/adr/`). It was first planned for 14 Dec as Epic 3 › Story 5 (#661182, #661183; they could not be deleted with the trainee role, see the note in Epic 3). The DEV VM task drops to 2 h and the monitoring task rises to 4 h, so both days stay at 8 h | The updated Documentation Guideline fixes the file names; moving them before the evidence pages link to them avoids broken links later |

## How to use this page

- Every ticket below has a description block (Goal / Approach / Done when). Copy the block into the ticket's **Description**. It is plain text, so it pastes the same way in Textile or Markdown.
- Numbering is by position only: Epic 1–5 (one per week), then Story 1, 2, … inside each Epic and Task 1, 2, … inside each Story. Numbers restart under every parent, so "Epic 2 › Story 1 › Task 3" names exactly one ticket. Every heading carries the real Redmine id.
- Set Assignee = yourself, Priority = Normal, and the start/due dates shown. Only Tasks get an estimate; Stories and Epics get their total from their Tasks, so leave their Estimated time empty. W1 estimates are the ones already in Redmine. If a date moves, re-plan openly.
- Fill **AI Contributed Hour** honestly on every task where an AI tool did part of the work.
- Epic subjects follow `W<n> <goal>`, with no dot after the week number.
- The W5 dates are written as 28 Dec. When the presentation order is shared after Checkpoint 4, move them to 29 Dec if your slot is on Tuesday.

## Overview

| Epic | Week goal | Dates | Stories | Tasks | Estimate |
|---|---|---|---|---|---|
| 1 | W1 Plan the engagement and run the application locally | 1–4 Dec, carry-over 7 Dec | 4 | 18 | 9.08 h |
| 2 | W2 Put the platform live in DEV and PROD | 7–11 Dec | 3 | 11 | 37 h |
| 3 | W3 Ship changes safely and see the platform's health | 14, 15, 17, 18 Dec | 4 | 11 | 32 h |
| 4 | W4 Make the platform ready for handover and freeze the release | 21–24 Dec (freeze 24 Dec 17:00) | 5 | 14 | 34 h |
| 5 | W5 Present and hand over | 28 or 29 Dec | 1 | 2 | 3 h |
| | **Total** | 19 working days | **17** | **56** | **115.08 h** |

No work on Wed 16 Dec (Victory Day) or Fri 25 Dec (Christmas). Stop the server before both.

## Daily load

Each working day has an 8-hour slot, and its task estimates add up to 8 h (the W1 carry-over and the document move are counted fully on 7 Dec). Working longer is allowed; the plan does not depend on it.

| Day | Tasks (estimate in h) | Total |
|---|---|---|
| Mon 7 Dec | W1 carry-over: #659862 (0.33), #659870 (0.5), #659871 (0.67), #659867 (0.5) · E1 S3 T5 move documents (1) · E2 S1 T1 k3s script (3) · E2 S1 T2 DEV VM (2) | 8 h |
| Tue 8 Dec | E2 S2 T1 buckets, network, SG + S3 step (4) · E2 S1 T3 data stores (4) | 8 h |
| Wed 9 Dec | E2 S2 T2 server and IAM (4) · E2 S2 T3 ECR and SSM (1) · E2 S3 T1 Jenkins (3) | 8 h |
| Thu 10 Dec | E2 S3 T2 Kustomize (4) · E2 S3 T3 Argo CD DEV (4) | 8 h |
| Fri 11 Dec | E2 S3 T4 Argo CD PROD (4) · E2 S3 T5 rebuild proof + CP2 evidence (4) | 8 h |
| Mon 14 Dec | E3 S1 T1 pipeline (4) · E3 S2 T1 monitoring (4) | 8 h |
| Tue 15 Dec | E3 S1 T2 promotion (4) · E3 S1 T3 canary (4) | 8 h |
| Thu 17 Dec | E3 S1 T4 rollback (1.5) · E3 S2 T2 Fluent Bit (1) · E3 S3 T1 SNS + alerts (2.5) · E3 S4 T1 export (3) | 8 h |
| Fri 18 Dec | E3 S3 T2 SLO (1.5) · E3 S3 T3 watchdog, schedule, CP3 evidence (3) · E3 S4 T2 Databricks bundle (3.5) | 8 h |
| Mon 21 Dec | E4 S1 T1 backups (4) · E4 S2 T1 NetworkPolicies (4) | 8 h |
| Tue 22 Dec | E4 S1 T2 restore + rebuild (4) · E4 S3 T1 data proofs (2) · E4 S3 T2 rebuild from raw (2) | 8 h |
| Wed 23 Dec | E4 S1 T3 failure tests (3) · E4 S2 T2 security review (2) · E4 S4 T1 cost report (1) · E4 S4 T2 runbook (2) · E4 S1 T4 booking-svc fixes (2, added 23 Dec) | 10 h |
| Thu 24 Dec | E4 S4 T3 recovery plan (2) · E4 S4 T4 final tech spec, ADRs, CP4 evidence (3) · E4 S5 T1 must-have re-check (1) · E4 S5 T2 tag + release declaration (2) | 8 h |
| Mon 28 Dec | E5 S1 T1 present + destroy (1) · E5 S1 T2 clean-up proof, reflection (2) | 3 h (presentation day) |

---

## Epic 1 — W1 Plan the engagement and run the application locally · #659091

`Epic 1 · 02 Dec → 07 Dec (Checkpoint 1 on 04 Dec; carry-over 07 Dec)`

```text
Goal: The client approves the plan at Checkpoint 1, and the application runs on my machine.
Approach: Write my own minimal cinema booking app (six services, two kinds of data store, a background job, three languages), put each component in a container and run the whole app locally with docker compose. Then write the BRD, WBS, Project Plan and Technical Specification v1, build the Redmine plan for all weeks, and prove early that my AWS access and the Databricks data path work.
Done when: The app is shown working locally end to end, the four documents and the Redmine plan are linked from the evidence page, and the data test has evidence (dated S3 object, matching volume file, job run with row count). All Stories below are closed. Carried over: Tasks still open on 04 Dec were re-planned to 07 Dec after the Checkpoint 1 review; the S3 step follows on 08 Dec in Epic 2 › Story 2 › Task 1.
```

### Story 1 — Build the application · #659272

`Story 1 · parent: Epic 1 · 02 Dec → 03 Dec`

```text
Goal: A small but real cinema booking product exists that meets the handbook's application rules, so the platform has something real to run.
Approach: Six services with one business job each (frontend, user, catalog, booking, payment, notification) plus a data generator, written in Go, Node.js/TypeScript and Python. PostgreSQL, MongoDB, Redis and RabbitMQ as data stores. Every service follows the same conventions: port 8080, /healthz, /readyz, /metrics, JSON logs, X-Request-ID, config from env, graceful shutdown, unit tests. Contracts are written in docs/ARCHITECTURE.md first.
Done when: All eight Tasks below are closed: every service's tests and linter pass and its README walkthrough has been run against the other services.
```

#### Task 1 — Create all service skeletons · #659273

`Task 1 · parent: Epic 1 › Story 1 · 02 Dec → 03 Dec · 0.7 h`

```text
Goal: Every service starts with the same production basics before any business code is written.
Approach: One folder per service under services/. Each skeleton has an HTTP server on 8080, /healthz, /readyz, /metrics (Prometheus format), JSON request logs with X-Request-ID, env-only config, graceful SIGTERM, one unit test and the language's linter. Root .gitignore added. No Docker, Kubernetes, Terraform or pipeline files in this first commit.
Done when: All six skeletons start locally and answer /healthz, /readyz and /metrics; every test and linter passes; the first commit contains application code only.
```

#### Task 2 — Implement the user service · #659305

`Task 2 · parent: Epic 1 › Story 1 · 02 Dec → 03 Dec · 0.5 h`

```text
Goal: Customers can register and log in, and other services can trust who the caller is without asking user-svc on every request.
Approach: Go service with POST /api/users/register, POST /api/users/login and GET /api/users/me. Passwords stored as bcrypt hashes in its own PostgreSQL database (users). Login issues an RS256 JWT (60 min) signed with a private key that only user-svc has. Table created at startup from an embedded idempotent schema.sql (ADR-035). /readyz checks the database.
Done when: Unit tests pass, go vet and gofmt are clean, and register → login → /me works against a real PostgreSQL.
```

#### Task 3 — Implement the catalog service · #659313

`Task 3 · parent: Epic 1 › Story 1 · 02 Dec → 03 Dec · 0.05 h`

```text
Goal: Customers and booking-svc can read movies, halls and shows with times, prices and seat layout.
Approach: Node.js 24 + TypeScript (Fastify) service with five public read-only endpoints under /api/catalog, MongoDB database catalog. Show dates are days in Asia/Dhaka. Indexes created at startup. npm run seed loads movies, halls and the next 7 days of shows with stable ids and upserts, so it can run every day safely (ADR-036). No JWT (ADR-037).
Done when: 34 tests pass, ESLint and tsc are clean, the seed loads data, and the endpoints return the seeded movies and shows from a real MongoDB.
```

#### Task 4 — Implement the payment service · #659326

`Task 4 · parent: Epic 1 › Story 1 · 02 Dec → 03 Dec · 0.5 h`

```text
Goal: Booking has a real payment step with a failure path, without any external payment provider.
Approach: Python 3.14 FastAPI service, internal only. POST /payments approves every card except the test card 4000000000000002 (declined). The idempotency key (= booking id) is UNIQUE in its own PostgreSQL database (payments), so a retried call returns the stored result and never charges twice. Only the last 4 card digits are stored; the number is never logged.
Done when: Tests prove approve, decline and idempotency (same key → same result, one row); ruff is clean; the service works against a real PostgreSQL.
```

#### Task 5 — Implement the booking service · #659341

`Task 5 · parent: Epic 1 › Story 1 · 02 Dec → 03 Dec · 0.67 h`

```text
Goal: Customers can see the seat map, hold seats for 5 minutes, pay and get a confirmed booking, with no seat ever sold twice.
Approach: Go service. Seat map = hall layout from catalog-svc minus booked seats (PostgreSQL bookings) minus held seats (Redis). Holds use Redis SET NX EX 300 per seat, all or nothing. Booking calls payment-svc with the booking id as idempotency key (2 s timeout, 1 retry). UNIQUE(show_id, seat_id) is the final guard. The booking.confirmed event goes to RabbitMQ through a transactional outbox, so no event is lost when RabbitMQ is down (ADR-038). Fix included: a seat that is already booked can no longer be held.
Done when: Unit and integration tests pass (20 concurrent holds → 1 winner; second booking of a seat refused; booked seat cannot be held); go vet and gofmt clean; the README walkthrough shows a confirmed booking and its event in RabbitMQ, also after RabbitMQ was stopped and restarted.
```

#### Task 6 — Implement the notification service · #659415

`Task 6 · parent: Epic 1 › Story 1 · 02 Dec → 03 Dec · 0.5 h`

```text
Goal: The customer gets an e-ticket after a booking, in the background, without slowing or failing the booking.
Approach: Python 3.14 consumer (pika) of booking.confirmed from a quorum queue with a dead-letter queue and a delivery limit (ADR-040). Manual ack, prefetch 1, duplicate events ignored by eventId. Sends the e-ticket by SMTP (Mailpit in DEV) or logs it when no SMTP host is set (PROD). Email addresses masked in logs. Health and metrics on a side thread.
Done when: 28 unit and 3 integration tests pass, ruff is clean, and the walkthrough shows: e-ticket in Mailpit; messages wait while the consumer is stopped and are sent after restart; a message that keeps failing ends in the DLQ after 6 attempts.
```

#### Task 7 — Implement the frontend service · #659441

`Task 7 · parent: Epic 1 › Story 1 · 02 Dec → 03 Dec · 0.67 h`

```text
Goal: Customers can book a ticket in the browser from start to finish.
Approach: React + Vite single-page app, relative /api/... calls through the gateway, a new X-Request-ID per call shown in error messages. Pages: movies, movie with day picker, seat map, login/register, checkout with countdown, confirmation, my bookings. Token in sessionStorage with auto-logout at expiry (ADR-041). Each error code has a clear message and next action.
Done when: 39 Vitest tests pass, ESLint and tsc are clean, vite build succeeds, and the full flow (browse → seats → login → hold → pay → confirmation → my bookings, plus a declined card) works against the running services.
```

#### Task 8 — Implement the data generator · #659553

`Task 8 · parent: Epic 1 › Story 1 · 02 Dec → 03 Dec · 0.5 h`

```text
Goal: The platform has realistic daily bookings to measure, alert on and report on, without real customers.
Approach: Python CLI (standard library only) that uses the public API like a customer: registers users, picks a show and adjacent free seats, holds them, then pays (most), declines (~5 %) or abandons (~10 %). User-Agent matinee-data-generator plus a fresh X-Request-ID on each call (ADR-026). Exits 1 only when most calls fail. Later runs as a CronJob.
Done when: 43 unit tests and 1 integration test pass, ruff is clean, and a run against the stack creates confirmed bookings that appear in the seat map and as e-tickets in Mailpit; the same SEED repeats the same choices.
```

### Story 2 — Run and test the application · #659575

`Story 2 · parent: Epic 1 · 03 Dec → 07 Dec`

```text
Goal: The whole application runs on my machine in containers, the way it will later run on Kubernetes.
Approach: One hardened image per component and a docker compose stack with all data stores, a Traefik gateway that mirrors the future HTTPRoutes, and no secret in any committed file. Then walk through the real booking flow in the browser from a fresh clone.
Done when: Both Tasks below are closed and the flow works through http://localhost:8000.
```

#### Task 1 — Write the Dockerfiles for every service · #659576

`Task 1 · parent: Epic 1 › Story 2 · 03 Dec → 03 Dec · 0.5 h`

```text
Goal: Every component has a small, secure, pinned image, and the whole app starts with one command.
Approach: Multi-stage Dockerfile and .dockerignore per component; non-root users, read-only root filesystem, pinned base images (Go on distroless by digest, Node alpine, Python slim with constraints.txt, nginx-unprivileged for the frontend); HEALTHCHECK on /readyz (ADR-042, ADR-043). docker-compose.yml with PostgreSQL (one login per database), MongoDB, Redis, RabbitMQ with its topology import, Mailpit and Traefik. Passwords only in a git-ignored .env made by scripts/new-local-secrets.ps1.
Done when: All 7 images build; all containers are healthy; register, hold, book, decline and e-ticket work through http://localhost:8000; every app container runs as non-root and cannot write to /.
```

#### Task 2 — Walk through the booking flow from a fresh clone and record the steps · #659862

`Task 2 · parent: Epic 1 › Story 2 · 04 Dec → 07 Dec · 0.33 h · carried over from 04 Dec`

```text
Goal: I have seen the application work as a customer sees it, and anyone can repeat the run from a fresh clone using my notes (Checkpoint 1 review, item 2).
Approach: In an empty folder: git clone, run scripts/new-local-secrets.ps1, docker compose up -d, wait until all containers are healthy. Open http://localhost:8000, book a ticket (movie → show → seats → login → pay), try the declined test card, check my bookings and the e-ticket in Mailpit (http://localhost:8025). Note anything that looks wrong as a Bug.
Done when: The full flow works in the browser from the fresh clone; the exact steps and commands are in the root README (Run locally); the ticket has the booking confirmation screenshot; any problem found is raised as a Bug.
```

### Story 3 — Write the plan and get it approved · #659863

`Story 3 · parent: Epic 1 · 04 Dec → 07 Dec`

```text
Goal: The client knows what I will deliver, how and when, and approves it at Checkpoint 1.
Approach: Write the four planning documents in deliverables/ from the design in docs/ARCHITECTURE.md and docs/DECISIONS.md, build the Redmine plan for every week, and put an evidence page in Redmine.
Done when: BRD, WBS, Project Plan, Technical Specification v1 and the architecture diagram v1 are in the repository, the Redmine plan W1–W5 exists with the 24 Dec freeze, and the evidence page links them all.
```

#### Task 1 — Write the BRD and scope · #659864

`Task 1 · parent: Epic 1 › Story 3 · 04 Dec → 04 Dec · 0.33 h`

```text
Goal: The client's needs, the scope and how each must-have will be accepted are written down and agreed.
Approach: Write deliverables/BRD.md: background, business goals, scope in and out, stakeholders, the 10 must-haves as business requirements with an acceptance check and checkpoint, constraints, assumptions and success measures.
Done when: BRD.md is pushed and every must-have 1–10 has an acceptance check and a checkpoint date.
```

#### Task 2 — Write the WBS and the project plan · #659865

`Task 2 · parent: Epic 1 › Story 3 · 04 Dec → 04 Dec · 0.33 h`

```text
Goal: The work is broken into deliverables and tasks and scheduled against the four checkpoints.
Approach: Write deliverables/WBS.md (Epic → Story → Task, the same tree as Redmine, with an estimate per task) and deliverables/PROJECT_PLAN.md (milestones, Gantt, proof per must-have, tool choices with ADRs, risks, cost estimate, engineering standards, daily routine). Updated to v1.1 on 07 Dec for the new schedule (freeze 24 Dec).
Done when: Both files are pushed; every WBS task matches a Redmine task and its estimate; holidays (16 and 25 Dec) are excluded from the schedule.
```

#### Task 3 — Write the Technical Specification v1 and draw the architecture diagram v1 · #659866

`Task 3 · parent: Epic 1 › Story 3 · 04 Dec → 04 Dec · 0.5 h`

```text
Goal: The client can see the initial design of DEV and PROD before I build it, in words and in one picture.
Approach: Write deliverables/TECH_SPEC_v1.md: DEV on a Vagrant VM with k3s and Jenkins, PROD on one EC2 t3a.medium with k3s built by Terraform, Argo CD in both, Argo Rollouts, Traefik Gateway API, ECR, secrets, monitoring, backups, security, data flow, naming and tags, capacity, open items. Draw the architecture diagram v1 in draw.io: the laptop with the DEV VM (Jenkins + k3s), GitHub, the AWS PROD server and its services, Databricks, and the numbered delivery flow. Export it as deliverables/architecture-v1.png, embed it at the top of the specification, and keep architecture-v1.drawio next to it as the editable source.
Done when: TECH_SPEC_v1.md, architecture-v1.png and architecture-v1.drawio are pushed, the diagram shows on GitHub, the .drawio opens in draw.io, and both follow the AWS rules (one t3a.medium, gp3 ≤ 30 GB, no NAT/EIP/LB, names and 5 tags) and list the open items.
```

#### Task 4 — Build the Redmine plan and the checkpoint 1 evidence page · #659867

`Task 4 · parent: Epic 1 › Story 3 · 04 Dec → 07 Dec · 0.5 h · carried over from 04 Dec`

```text
Goal: The client can follow my plan week by week in Redmine and check Checkpoint 1 from one page (Checkpoint 1 review, item 3).
Approach: Re-plan to the new schedule (freeze 24 Dec, presentations 28/29 Dec) in the Redmine plan v1.1 (now docs/redmine-plan.md), WBS and Project Plan. Create Epics W2–W5 with their Stories and Tasks from the Redmine plan (dates, estimates, descriptions); add descriptions and the new dates to the existing W1 tickets. Write one wiki evidence page linking the four planning documents, the architecture diagram, the Redmine plan, the local demo (#659862) and the data test (#659870, #659871 and the S3 object from Epic 2 › Story 2 › Task 1).
Done when: Every Epic has Stories and Tasks with dates and estimates, nothing floats without a parent, and the evidence page is published with all links working, except the dated S3 object, whose link is added on 08 Dec in Epic 2 › Story 2 › Task 1.
```

#### Task 5 — Move the documents to the guideline names and split the ADRs into docs/adr/ · #661220

`Task 5 · parent: Epic 1 › Story 3 · 07 Dec → 07 Dec · 1 h`

```text
Goal: Documents 1–5 have the Documentation Guideline's names and locations before any evidence page links to them, and the later documents can be written straight into the right files.
Approach: git mv deliverables/BRD.md → docs/01-brd.md, WBS.md → docs/02-wbs.md, PROJECT_PLAN.md → docs/03-project-plan.md, TECH_SPEC_v1.md → docs/04-technical-specification.md, the architecture diagram (.drawio + .png) → docs/diagrams/, REDMINE_PLAN.md → docs/redmine-plan.md. Split docs/DECISIONS.md into docs/adr/0001-<decision>.md … (one file per ADR, same numbers, index in docs/adr/README.md). Update every link (README, CLAUDE.md, ARCHITECTURE.md, BUILD_PLAN.md, WORKFLOW.md, the documents themselves). History is kept by git mv. Moved here from 14 Dec (old #661183).
Done when: All files are in place, a grep for the old paths finds nothing, every relative link resolves, and the Checkpoint 1 evidence page (#659867) links to the new paths.
```

### Story 4 — Prove AWS and Databricks access · #659868

`Story 4 · parent: Epic 1 · 04 Dec → 07 Dec`

```text
Goal: The risky outside dependencies (AWS permissions and the Databricks data path) are proven early, so they cannot surprise me late.
Approach: Set up my AWS access safely and fix the region. Generate real booking data with the running app, export it to a dated CSV in the shape of the daily export, and load it into a Databricks volume and a table with a job. The S3 step (aws s3 cp to the data-raw bucket) is done on 08 Dec in Epic 2 › Story 2 › Task 1, once Terraform has created the bucket.
Done when: All three Tasks below are closed with evidence, and the dated S3 object, the matching volume file and the job run with its row count are linked from the evidence page.
```

#### Task 1 — Set up AWS access and choose the region · #659869

`Task 1 · parent: Epic 1 › Story 4 · 04 Dec → 04 Dec · 0.33 h`

```text
Goal: I can use AWS from the command line safely, in one fixed region.
Approach: Create a new access key for my IAM user, turn on MFA, configure the AWS CLI profile on my laptop (key never in the repo). Choose the region (us-east-1, the cheapest) and accept ADR-032.
Done when: aws sts get-caller-identity shows my user, MFA is on, and ADR-032 is Accepted with the region.
```

#### Task 2 — Generate real booking data with the app and export it to CSV · #659870

`Task 2 · parent: Epic 1 › Story 4 · 04 Dec → 07 Dec · 0.5 h · carried over from 04 Dec`

```text
Goal: Real data made by the running app, in the same shape and dated path the daily export will have later.
Approach: Start the app with docker compose up, then run the data generator through the API (docker compose --profile tools run --rm data-generator, e.g. BOOKINGS=50). Export the bookings table with the read-only etl_reader login (psql \copy ... WITH CSV HEADER) to bookings/date=YYYY-MM-DD/bookings.csv (the export day) in a folder outside the repository. Write the commands on the ticket so the run can be repeated from a fresh clone.
Done when: The dated CSV has a header and the same number of rows as SELECT count(*) FROM bookings (both shown on the ticket); no data file is committed.
```

#### Task 3 — Create the Databricks account and load the CSV into a volume and a table · #659871

`Task 3 · parent: Epic 1 › Story 4 · 04 Dec → 07 Dec · 0.67 h · carried over from 04 Dec`

```text
Goal: Prove the Databricks half of the data path once (CSV → volume → job → table), as the data guideline asks for week 1.
Approach: Create a Databricks Free Edition account with my own email and a token (kept only on my laptop, later in SSM). Create a Unity Catalog volume in workspace.default and upload the same dated CSV to bookings/date=YYYY-MM-DD/ with the Databricks CLI (databricks fs cp) or the UI. A small notebook job reads it into a table; run it once.
Done when: The file is in the volume under the same dated path as the CSV, the job run succeeds (run link on the ticket), and the table shows the same row count as the CSV; no token is in the repository.
```

---

## Epic 2 — W2 Put the platform live in DEV and PROD · #661142

`Epic 2 · 07 Dec → 11 Dec`

```text
Goal: The application runs in DEV (VM on my laptop) and in PROD (AWS), both built only from code, every service in containers on Kubernetes (must-haves 1–3).
Approach: One bootstrap script installs k3s in both environments. Vagrant builds the DEV VM; Terraform builds the PROD network, server and supporting AWS services. Jenkins on the DEV VM builds the images into ECR; Argo CD in each cluster deploys the Kustomize manifests from Git.
Done when: At Checkpoint 2 (Fri 11 Dec) the app works at http://matinee.local and https://<public-ip>/, both environments are rebuilt from code in front of the client, and every AWS resource has the right name and 5 tags. All Stories below are closed.
```

### Story 1 — DEV cluster runs on a VM built from code · #661143

`Story 1 · parent: Epic 2 · 07 Dec → 08 Dec`

```text
Goal: A DEV Kubernetes cluster that anyone can rebuild from the repository with one command.
Approach: Shared install-k3s.sh, a Vagrantfile that runs it, and the data stores as StatefulSets.
Done when: vagrant destroy -f && vagrant up gives a running k3s with PostgreSQL, MongoDB, Redis and RabbitMQ ready.
```

#### Task 1 — Write the shared k3s install script with the Gateway API · #661144

`Task 1 · parent: Epic 2 › Story 1 · 07 Dec → 07 Dec · 3 h`

```text
Goal: DEV and PROD get the same Kubernetes, installed the same way (ADR-012).
Approach: infra/bootstrap/install-k3s.sh: pinned k3s version, idempotent, parameters for DEV/PROD. Writes the Traefik HelmChartConfig that turns on the Gateway API provider and turns off the chart's default Gateway; makes sure the Gateway API CRDs exist; in PROD creates the self-signed matinee-tls Secret and the HTTP → HTTPS redirect.
Done when: Running the script twice on a fresh Ubuntu 24.04 machine gives a Ready node and a GatewayClass traefik, with no error on the second run.
```

#### Task 2 — Build the DEV VM from a Vagrantfile · #661145

`Task 2 · parent: Epic 2 › Story 1 · 07 Dec → 07 Dec · 2 h`

```text
Goal: DEV is a real virtual machine defined in code (must-haves 1 and 2).
Approach: infra/dev-vm/Vagrantfile: Ubuntu 24.04, VirtualBox, 4 vCPU, 7 GiB (ADR-046), private IP 192.168.56.10, provisioned by install-k3s.sh. Add matinee.local names to the Windows hosts file. Check VirtualBox speed on top of Hyper-V (fallback: Hyper-V provider, ADR-010).
Done when: vagrant up from an empty state gives a Ready k3s node reachable at 192.168.56.10, and kubectl works from the laptop.
```

#### Task 3 — Run the data stores as StatefulSets in DEV · #661146

`Task 3 · parent: Epic 2 › Story 1 · 08 Dec → 08 Dec · 4 h`

```text
Goal: PostgreSQL, MongoDB, Redis and RabbitMQ run inside Kubernetes with their data on persistent volumes (ADR-013).
Approach: Own StatefulSets with pinned official images in namespace data under deploy/platform/. Reuse the existing init files as ConfigMaps: init-databases.sh (one login per database), init-catalog-user.js, and the RabbitMQ definitions import run as a Job before booking-svc. Resource requests and limits from the memory budget.
Done when: All four pods are Ready, the databases and logins exist, the RabbitMQ queues exist, and data survives deleting a pod.
```

### Story 2 — PROD infrastructure is built from code on AWS · #661147

`Story 2 · parent: Epic 2 · 08 Dec → 09 Dec`

```text
Goal: Everything PROD needs on AWS exists only because Terraform created it.
Approach: Terraform prod stack in infra/terraform/prod with S3 state, split into network, compute, IAM and storage files; 5 tags through default_tags; names trainee-30246-matinee-*.
Done when: terraform apply creates the whole PROD side and terraform plan afterwards shows no changes; nothing was made in the console.
```

#### Task 1 — Create the state and data buckets, the network and the security group with Terraform · #661148

`Task 1 · parent: Epic 2 › Story 2 · 08 Dec → 08 Dec · 4 h`

```text
Goal: Terraform state lives in S3, the raw-data bucket exists, and a private-by-default network has only the web ports open (ADR-014, ADR-029). This also completes the Checkpoint 1 data test with its S3 step.
Approach: First a small state-bootstrap stack (local state) creates trainee-30246-matinee-s3-iac-state (versioned, SSE-S3, public access blocked) and trainee-30246-matinee-s3-data-raw (the same settings), which must survive a rebuild of prod. Then the prod stack, with its state in that bucket (native S3 locking): VPC in the assigned CIDR, one public subnet, internet gateway, route table, free S3 gateway endpoint. Security group trainee-30246-matinee-sg-app: inbound 80 and 443 only (no 22, no 6443), outbound all. Push the dated W1 CSV (#659870) to s3://trainee-30246-matinee-s3-data-raw/bookings/date=YYYY-MM-DD/bookings.csv with aws s3 cp and link the object on the checkpoint 1 evidence page (#659867).
Done when: Both buckets and the network exist with the right names and 5 tags; the prod state file is in the state bucket; the SG has only 80 and 443 inbound; terraform plan shows no changes; the dated S3 object exists and is linked.
```

#### Task 2 — Create the server, volumes and IAM roles with Terraform · #661149

`Task 2 · parent: Epic 2 › Story 2 · 09 Dec → 09 Dec · 4 h`

```text
Goal: The PROD server comes up by itself with k3s installed and only the access it needs.
Approach: EC2 t3a.medium, Ubuntu 24.04, IMDSv2 required (hop limit 2), CPU credits standard, gp3 root + data volume (≤ 30 GB total, ADR-033), user-data runs install-k3s.sh (the public IP is not written to SSM: the role boundary has no ssm:PutParameter, ADR-049; it is read with describe-instances and later sent by SNS). Roles ec2, export, ci and scheduler with the boundary and least privilege; check that the boundary allows sts:AssumeRole from role-ec2 into role-export (ADR-031). Admin access by SSM Session Manager only.
Done when: The instance is running, an SSM session opens, kubectl get nodes shows Ready, every role carries the boundary and 5 tags, and the AssumeRole result is recorded in ADR-031.
```

#### Task 3 — Create the ECR repositories and SSM parameters with Terraform · #661150

`Task 3 · parent: Epic 2 › Story 2 · 09 Dec → 09 Dec · 1 h`

```text
Goal: The registry and the secret store PROD needs at Checkpoint 2 exist from code.
Approach: One ECR repository per component (immutable tags, scan on push); SSM SecureString parameters for the app secrets (values set outside Git). The SNS topic moves to Epic 3 › Story 3 › Task 1 and the start/stop schedule to Epic 3 › Story 3 › Task 3. Until then the server is stopped by hand (aws ec2 stop-instances) every evening and before the weekend.
Done when: All repositories and parameters exist with names and 5 tags, and terraform plan shows no changes.
```

### Story 3 — Every service runs on Kubernetes, deployed by Argo CD · #661151

`Story 3 · parent: Epic 2 · 09 Dec → 11 Dec`

```text
Goal: The application runs in both clusters, deployed from Git, from images built by Jenkins.
Approach: Jenkins on the DEV VM builds and pushes the images, Kustomize describes each service, secret controllers supply passwords, Argo CD keeps each cluster equal to Git.
Done when: Argo CD shows every app Synced and Healthy in DEV and PROD, and a booking works in both environments.
```

#### Task 1 — Run Jenkins on the DEV VM and push every image to ECR · #661152

`Task 1 · parent: Epic 2 › Story 3 · 09 Dec → 09 Dec · 3 h`

```text
Goal: Images are built by CI, not by hand on my laptop (ADR-015).
Approach: ci/jenkins/: Jenkins in Docker Compose on the VM, configured as code (JCasC, pinned plugins), polling GitHub. A first job builds every component and pushes trainee-30246-matinee-ecr-<component>:<git-sha> with the CI user trainee-30246-matinee-user-ci (ECR push only, ADR-049). A small job refreshes the ECR pull secret for DEV.
Done when: Jenkins comes up configured from the repo after a container restart, and every image tag is in ECR.
```

#### Task 2 — Write the Kustomize manifests and HTTPRoutes for every service · #661153

`Task 2 · parent: Epic 2 › Story 3 · 10 Dec → 10 Dec · 4 h`

```text
Goal: Each service is described once and configured per environment (ADR-018, ADR-034).
Approach: deploy/apps/<service>/base (workload, Services, HTTPRoute for public services, ConfigMap) and overlays/dev and overlays/prod (image tag, replicas, URLs). Probes, requests/limits, non-root, read-only root FS. matinee-gateway Gateway in deploy/platform/gateway. CronJobs for the catalog seed and the data generator.
Done when: kustomize build works for every overlay, and applying DEV gives running pods and a working app at http://matinee.local.
```

#### Task 3 — Install Argo CD and Sealed Secrets in DEV · #661154

`Task 3 · parent: Epic 2 › Story 3 · 10 Dec → 10 Dec · 4 h`

```text
Goal: The DEV cluster deploys itself from Git, and no secret is in Git in plain text (ADR-016, ADR-020).
Approach: Argo CD (trimmed, pinned chart) in the DEV cluster with an app-of-apps root in deploy/argocd/dev, auto-sync with self-heal and prune. Sealed Secrets controller and sealed secrets in Git, with the same Secret names and keys PROD will use.
Done when: Argo CD shows every DEV app Synced and Healthy, and the app works at http://matinee.local.
```

#### Task 4 — Install Argo CD and External Secrets in PROD · #661155

`Task 4 · parent: Epic 2 › Story 3 · 11 Dec → 11 Dec · 4 h`

```text
Goal: The PROD cluster deploys itself from Git, with secrets read from SSM (ADR-016, ADR-020).
Approach: The same trimmed Argo CD chart in the PROD cluster with an app-of-apps root in deploy/argocd/prod, auto-sync with self-heal and prune. External Secrets Operator reads the SSM parameters with the instance role and creates the same Secret names and keys as DEV.
Done when: Argo CD shows every PROD app Synced and Healthy, and the app works at https://<public-ip>/.
```

#### Task 5 — Prove both environments rebuild from code and prepare the checkpoint 2 evidence · #661156

`Task 5 · parent: Epic 2 › Story 3 · 11 Dec → 11 Dec · 4 h`

```text
Goal: Show that nothing depends on manual steps (must-have 2), and that PROD fits its memory budget.
Approach: vagrant destroy/up and terraform destroy/apply, time both, check the app afterwards. Measure memory on PROD (kubectl top) against the budget in the Technical Specification. Write the checkpoint 2 evidence page. Stop the server before the weekend.
Done when: Both rebuilds end with a working app, the times and memory numbers are recorded, and the evidence page is in Redmine.
```

---

## Epic 3 — W3 Ship changes safely and see the platform's health · #661166

`Epic 3 · 14 Dec → 18 Dec (no work 16 Dec)`

```text
Goal: A change reaches PROD automatically and safely, and every service's health is visible with alerts (must-haves 4–5). The daily data flow starts so history builds up for Checkpoint 4.
Approach: One shared Jenkins pipeline with tests and security checks, promotion of the same image from DEV to PROD with approval, Argo Rollouts canary with automatic rollback, Prometheus/Grafana/Alertmanager with SLOs, logs in CloudWatch, the start/stop schedule, and the daily export to Databricks.
Done when: At Checkpoint 3 (Fri 18 Dec) a commit is shown travelling to PROD, a bad release is rolled back without downtime, an alert email arrives when a service breaks, and the SLOs are measured. All Stories below are closed.
```

Note: the old Story 5 #661182 and its Task #661183 (document move, 14 Dec) were replaced by Epic 1 › Story 3 › Task 5 #661220 on 7 Dec. The trainee role cannot delete tickets, so they are to be deleted by a Redmine admin; until then they still add 1 h to this Epic in Redmine.

### Story 1 — A change reaches PROD automatically and safely · #661167

`Story 1 · parent: Epic 3 · 14 Dec → 17 Dec`

```text
Goal: Releasing is boring: tested, security-checked, the same build as DEV, with my approval as the only manual step (must-have 4).
Approach: Shared pipeline → ECR → tag commit to DEV → smoke tests → approval → same tag to PROD → canary with analysis.
Done when: One code change is shown going to PROD through the pipeline, and a bad release is rolled back automatically.
```

#### Task 1 — Write the shared Jenkins pipeline with tests and security checks · #661168

`Task 1 · parent: Epic 3 › Story 1 · 14 Dec → 15 Dec · 4 h`

```text
Goal: Every change is checked before it can become an image.
Approach: ci/pipelines/ shared pipeline + a thin Jenkinsfile per service. Builds only the service whose files changed; deploy-only commits trigger nothing. Steps: lint → unit tests → gitleaks → Semgrep → docker build → Trivy (fail on fixable HIGH/CRITICAL) → push to ECR on main only.
Done when: A pull request runs the checks for its service only; a planted test secret or failing test stops the pipeline; a merge pushes the image.
```

#### Task 2 — Promote the same image from DEV to PROD with approval · #661169

`Task 2 · parent: Epic 3 › Story 1 · 15 Dec → 16 Dec · 4 h`

```text
Goal: PROD runs exactly the build that passed DEV, and only after my approval (ADR-019).
Approach: After the push, Jenkins commits the tag to overlays/dev (refs #ticket deploy dev …), waits for Argo CD DEV to be healthy, runs smoke tests, asks "Deploy <service> <sha> to PROD?", then commits the same tag to overlays/prod. Jenkins never touches the PROD cluster directly.
Done when: One change reaches PROD with a single Proceed click, and Git history shows the dev and prod commits with the same tag.
```

#### Task 3 — Release with an Argo Rollouts canary and automatic analysis · #661170

`Task 3 · parent: Epic 3 › Story 1 · 15 Dec → 17 Dec · 4 h`

```text
Goal: A new version gets a small share of traffic first and is promoted only if it behaves (ADR-017).
Approach: Install Argo Rollouts (pinned) with the Gateway API plugin. Business services become Rollouts with stable and canary Services: 20 % → 50 % → 100 %, Prometheus analysis on error rate and p95 latency. Public services move HTTPRoute weights; payment and notification use replica-based canary. Argo CD ignores the route weights.
Done when: A good release passes all canary steps by itself in PROD and Argo CD stays Synced.
```

Note 17 Dec: details in ADR-061 (plugin copied from its pinned image by an init container; checks on the canary pods only, 5xx ≤ 5 %, p95 ≤ 2.5 s, judged from 20 requests in 2 min). Resolved 17 Dec, 4 h; proven in PROD with catalog-svc `01a3736` (PRs #52–#56).

#### Task 4 — Roll back a bad release without downtime · #661171

`Task 4 · parent: Epic 3 › Story 1 · 17 Dec → 17 Dec · 1.5 h`

```text
Goal: Prove that a broken release never takes the app down (must-have 4).
Approach: Release a deliberately broken version (e.g. returns 500 on one route) while the data generator sends traffic. Watch the analysis fail and the canary abort, then git revert the prod commit so Git matches the cluster.
Done when: The rollout aborts by itself, traffic returns to the stable version, and the booking API keeps answering during the whole test.
```

Note 17 Dec: proven in PROD (PRs #58, #59). booking-svc with a wrong `CATALOG_URL` in the pod template stayed Ready but its seat map answered 503; under 6 load loops the analysis failed at 20 % and the route went back to 100/0 by itself ~90 s after the canary started. 103 of ~2 400 requests in that window got 503 (the canary's share), none after; the stable pods answered throughout. Then `git revert` so Git matches the cluster. Finding: Argo CD did not apply the revert, because its server-side diff does not see a field removed from Git while the apps are applied client-side; the line was removed by hand with `kubectl patch` and the Rollout went Healthy with no new pod. Follow-up: `ServerSideApply=true` on the app Applications.

### Story 2 — Every service's health is visible · #661172

`Story 2 · parent: Epic 3 · 14 Dec → 17 Dec`

```text
Goal: Anyone can see at a glance whether each service is healthy (must-have 5).
Approach: Trimmed Prometheus stack with Grafana dashboards, and logs shipped off the server to CloudWatch.
Done when: Grafana shows rate, errors and duration for every service in both clusters, and PROD logs are searchable in CloudWatch.
```

#### Task 1 — Install the monitoring stack and Grafana dashboards · #661173

`Task 1 · parent: Epic 3 › Story 2 · 14 Dec → 17 Dec · 4 h`

```text
Goal: Metrics for every service and the server are collected and shown (ADR-021).
Approach: kube-prometheus-stack (pinned, trimmed, 3-day retention) via Argo CD in both clusters; scrape every /metrics; Grafana runs on my laptop (WSL, Docker, ADR-044) with dashboards as code: platform overview, one per service (RED), RabbitMQ queue depth; it reads DEV Prometheus directly and PROD Prometheus through an SSM port forward.
Done when: All targets are up in Prometheus and every dashboard shows live data from the data generator's traffic.
```

Note 17 Dec: the plain `prometheus` chart replaces kube-prometheus-stack (ADR-060): no operator, ~100 MiB less in PROD, where ~1 GiB is left.

#### Task 2 — Ship the logs to CloudWatch with Fluent Bit · #661174

`Task 2 · parent: Epic 3 › Story 2 · 16 Dec → 16 Dec · 1 h`

```text
Goal: PROD logs survive a server loss and can be searched in one place.
Approach: Fluent Bit (pinned chart) sends container logs to CloudWatch Logs /trainee-30246/matinee/<service>, 7-day retention set by Terraform, using the instance role.
Done when: A request id from the frontend can be found in the booking-svc log group in CloudWatch.
```

Note 16 Dec: moved from 17 to 16 Dec and done a day early. It needs no Prometheus, and role-ec2 and Argo CD in PROD were already in place (ADR-059). Resolved 16 Dec, 1 h.

### Story 3 — Alerts fire before customers notice · #661175

`Story 3 · parent: Epic 3 · 17 Dec → 18 Dec`

```text
Goal: I am told when something breaks, and the agreed service level is measured (must-have 5).
Approach: Alertmanager to SNS email (PROD) and Mailpit (DEV), SLO burn-rate alerts, and a CloudWatch watchdog for the case where the whole server is down.
Done when: Breaking a service sends an alert email, and the SLO dashboard shows the measured availability and latency.
```

#### Task 1 — Create the SNS topic and send alerts to SNS email and Mailpit · #661176

`Task 1 · parent: Epic 3 › Story 3 · 17 Dec → 17 Dec · 2.5 h`

```text
Goal: Alerts reach a person, at no extra cost (ADR-022). The SNS topic moved here from Epic 2 › Story 2 › Task 3.
Approach: Terraform SNS topic trainee-30246-matinee-sns-alerts with my email subscription. Alertmanager SNS receiver with the instance role in PROD, SMTP to Mailpit in DEV. Rules as code: pod crash-looping, deployment unavailable, DLQ not empty, queue growing, disk > 80 %, memory > 90 %, job failed.
Done when: The SNS subscription is confirmed, and scaling booking-svc to zero sends an alert email within minutes, and a resolved message after it comes back.
```

Note 17 Dec: written as planned (ADR-062). The email address is a Terraform variable in the ignored `terraform.tfvars`, not in Git. Alertmanager publishes with the server's role (no key). Because our services are Argo Rollouts, "booking-svc scaled to zero" is caught by a rule that compares the Service with the pods answering `/metrics` (ServiceNotServing); the test pauses Argo CD auto-sync first, or self-heal would bring the pods back before the alert fires. Proven in PROD the same evening (PR #61): subscription confirmed; booking-svc scaled to zero → "[FIRING] ServiceNotServing (prod)" email at 14:43 UTC, "RESOLVED" email at 14:48 after it came back.

#### Task 2 — Measure the SLOs with burn-rate alerts · #661177

`Task 2 · parent: Epic 3 › Story 3 · 18 Dec → 18 Dec · 1.5 h`

```text
Goal: The client and I agree on a service level and can see whether it is met.
Approach: SLO 1: 99.5 % of booking API requests non-5xx; SLO 2: 95 % under 500 ms; operating hours, 7-day window. Rules generated with Sloth and committed as a plain rule file of the Prometheus chart (no operator, ADR-060); an SLO dashboard in Grafana.
Done when: The SLO dashboard shows current values and error budget, and the burn-rate alerts are loaded.
```

Note 18 Dec: done as planned with Sloth v0.16.0 and 7-day windows (ADR-063, PR #63). No operator (ADR-060), so the rules are a plain rule file of the Prometheus chart, not a `PrometheusRule`. Prometheus keeps 7 days now (capped at 1 GiB), as the window needs. Proven the same morning: rules loaded and the 4 burn-rate alert rules inactive in PROD; PROD dashboard at 04:14 UTC: availability 100 %, latency 100 %, error budget 100 % left; DEV (slow VM) latency 97.87 % with 57.5 % budget left, and its burn-rate alert reached Mailpit (firing 03:59 UTC, resolved 04:09, firing again 04:14). The 7-day values start at the deploy and cover a full week from 25 Dec.

#### Task 3 — Add the CloudWatch watchdog and the start/stop schedule, and prepare the checkpoint 3 evidence · #661178

`Task 3 · parent: Epic 3 › Story 3 · 18 Dec → 18 Dec · 3 h`

```text
Goal: A dead server is also reported, the server only runs in working hours (must-have 9), and Checkpoint 3 can be checked from one page. The schedule moved here from Epic 2 › Story 2 › Task 3.
Approach: Terraform CloudWatch alarm on StatusCheckFailed with the EC2 recover action and SNS. Terraform EventBridge Scheduler: start 09:00 / stop 19:00 Asia/Dhaka Mon–Fri with role-scheduler. Write the checkpoint 3 evidence page (pipeline run, canary, rollback, dashboards, alert email, SLO).
Done when: The alarm and the schedules exist with the right names and tags, the schedule has stopped the server once on its own, and the evidence page is in Redmine.
```

Note 11 Dec: the schedule part was brought forward to 11 Dec after the Checkpoint 2 review (ADR-056, `infra/terraform/prod/scheduler.tf`) and tested (stopped and started by the schedule, app healthy by itself); the watchdog alarm and the checkpoint 3 page stay on 18 Dec.

Note 18 Dec: the watchdog is two alarms, not one (ADR-064): AWS accepts the recover action only on `StatusCheckFailed_System` (AWS's hardware), so a second alarm on `StatusCheckFailed_Instance` (our OS: hang, out of memory) reboots the server. Both email the alerts topic when they fire and when they clear. Code: `infra/terraform/prod/watchdog.tf`. Proven the same morning (PR #65) by forcing each alarm: the instance alarm rebooted the server (05:20:43 UTC), which came back with all applications healthy by itself; the system alarm called the recover action without error, and EC2 left the healthy server in place; every ALARM and OK email arrived.

### Story 4 — The daily data flow runs by itself · #661179

`Story 4 · parent: Epic 3 · 17 Dec → 18 Dec`

```text
Goal: Every working day, the day's bookings reach a report automatically (must-have 8), starting early enough to show several days by Checkpoint 4.
Approach: Export CronJob → S3 raw → Databricks volume → Databricks job (bronze → silver → gold) defined as an Asset Bundle.
Done when: The scheduled run works on its own for the first day and the gold tables have numbers.
```

#### Task 1 — Export the day's data to S3 and Databricks with a CronJob · #661180

`Task 1 · parent: Epic 3 › Story 4 · 18 Dec → 18 Dec · 3 h`

```text
Goal: The day's new and changed bookings and shows are kept raw and sent to Databricks every day (ADR-025).
Approach: data/export Python job as a CronJob at 18:00 Asia/Dhaka (after the generator's 17:30 run, ADR-065), Mon–Fri, with a date parameter: bookings by updated_at via the read-only etl_reader login, shows with capacity from catalog-svc, CSV to s3://trainee-30246-matinee-s3-data-raw/<entity>/date=YYYY-MM-DD/ (never edited), same files to the volume, then run the Databricks job with the date. Uses role-export; token from SSM. In DEV the CronJob is suspended and keeps files in its pod (no MinIO, ADR-065).
Done when: A run creates the day's files in S3 and in the volume and starts the Databricks job.
```

#### Task 2 — Clean and report the data with a Databricks Asset Bundle · #661181

`Task 2 · parent: Epic 3 › Story 4 · 18 Dec → 18 Dec · 3.5 h`

```text
Goal: Raw files become trusted business numbers in a dashboard, defined as code.
Approach: data/databricks bundle deployed with the Databricks CLI: bronze (as loaded) → silver (types fixed, duplicates removed, MERGE on booking_id, checks: not empty, no duplicates, required fields, sensible values, totals match) → gold (daily_movie_sales, daily_show_occupancy, daily_kpis) → AI/BI dashboard. Failure email on the job.
Done when: The job runs for one day from the export, the checks pass, and the dashboard shows that day's numbers.
```

---

## Epic 4 — W4 Make the platform ready for handover and freeze the release · #661184

`Epic 4 · 21 Dec → 24 Dec (Checkpoint 4 and final freeze on 24 Dec, 17:00)`

```text
Goal: Data is protected and failures are rehearsed, the platform is secure, the daily report is trusted, the cost is known, the documents let someone else run it (must-haves 6–10), and the final release is tagged and declared by the freeze.
Approach: Backups and drills, security hardening and review, data-flow proofs, cost report from Cost Explorer, the handover documents, then a last check of every must-have, the v1.0.0 tag and the release declaration.
Done when: By Thu 24 Dec 17:00 a restore and a recovery are shown with measured RTO/RPO, the security measures and data proofs are shown, the Operations Runbook, Recovery Plan and Test Report, Cost Report, final Technical Specification and all decision records are linked from the checkpoint 4 evidence page, v1.0.0 is tagged, and the release declaration is on Redmine. The server is stopped before 25 Dec. All Stories below are closed.
```

### Story 1 — Data is protected and failures are rehearsed · #661185

`Story 1 · parent: Epic 4 · 21 Dec → 23 Dec`

```text
Goal: Losing a pod, a database or the whole server does not scare us (must-have 6).
Approach: Daily logical backups, a timed restore and a timed full rebuild, and a set of failure tests.
Done when: A restore and a full rebuild have been timed, the failure tests are recorded, and RTO and RPO are stated.
```

#### Task 1 — Back up the databases to S3 · #661186

`Task 1 · parent: Epic 4 › Story 1 · 21 Dec → 21 Dec · 4 h`

```text
Goal: There is always a recent copy of the data outside the cluster (ADR-023).
Approach: Backup CronJob at 18:30: pg_dump of each database and mongodump to s3://trainee-30246-matinee-s3-backup/<store>/date=YYYY-MM-DD/ (bucket with 14-day lifecycle, created here by Terraform). No volume snapshots: the academy boundary has no ec2:CreateSnapshot (ADR-049). Alert if the backup job fails.
Done when: The day's dump files are in S3 under the right prefix, and files older than 14 days are removed by the lifecycle rule.
```

#### Task 2 — Restore a database and time a full rebuild · #661187

`Task 2 · parent: Epic 4 › Story 1 · 22 Dec → 22 Dec · 4 h`

```text
Goal: Prove the backups can actually be used, and measure how long recovery takes.
Approach: Drill 1: drop the bookings database and restore it from S3 into the running cluster. Drill 2: terraform destroy → terraform apply → Argo CD sync → restore all data; time every step.
Done when: Both drills end with the old bookings visible in the app; the measured RTO and RPO are recorded.
```

#### Task 3 — Run the failure tests and record the results · #661188

`Task 3 · parent: Epic 4 › Story 1 · 23 Dec → 23 Dec · 3 h`

```text
Goal: Show that the platform recovers from common failures by itself.
Approach: While the data generator runs: delete app pods; kill the PostgreSQL pod; stop notification-svc (bookings continue, messages wait in the queue); kill RabbitMQ; reboot the server. For each: what was seen, alert received, time to recover.
Done when: Every test is in the recovery test report with its result and recovery time.
```

#### Task 4 — Fix the booking-svc faults found by the failure tests and release the fix · #664523

`Task 4 · parent: Epic 4 › Story 1 · 23 Dec → 23 Dec · 2 h · added 23 Dec (found by Task 3, not in the v1.1 plan)`

```text
Goal: The two booking-svc faults found by the failure tests (#661188) are fixed in PROD before the freeze.
Approach: Outbox: both booking-svc pods sent the same unsent rows (test 3: 38 messages for 20 bookings); each relay round now takes its rows with FOR UPDATE SKIP LOCKED in one transaction (ADR-073). Seat map: it answered 500 instead of 503 DEPENDENCY_UNAVAILABLE while PostgreSQL was down (test 2); a PostgreSQL or Redis read error now gives 503. Unit and integration tests, then the release through Jenkins (DEV, approval, PROD) and the Argo Rollouts canary.
Done when: The tests pass, the new booking-svc image runs in PROD after the canary, the events published in PROD match the bookings confirmed, and a repeat of the PostgreSQL pod kill shows 503, not 500, on the seat map.
```

### Story 2 — The platform is secure · #661189

`Story 2 · parent: Epic 4 · 21 Dec → 23 Dec`

```text
Goal: No secrets in code or images, only the access each part needs, nothing public that need not be (must-have 7).
Approach: Network and pod restrictions inside the cluster, then a review of IAM, secrets and image scans.
Done when: Both Tasks below are closed and the security section of the final Technical Specification describes what is in place.
```

#### Task 1 — Lock down traffic with NetworkPolicies and Pod Security · #661190

`Task 1 · parent: Epic 4 › Story 2 · 21 Dec → 21 Dec · 4 h`

```text
Goal: Each pod can talk only to what it needs.
Approach: Default-deny NetworkPolicies per namespace, then explicit allows (Traefik → public services; booking → catalog, payment, Redis, RabbitMQ, PostgreSQL; payment → PostgreSQL; and so on; Prometheus → /metrics). Pod Security Standard restricted on namespace matinee.
Done when: The app still works end to end, and a test pod cannot reach payment-svc or the databases.
```

#### Task 2 — Review IAM, secrets and image scans · #661191

`Task 2 · parent: Epic 4 › Story 2 · 23 Dec → 23 Dec · 2 h`

```text
Goal: Confirm least privilege and that no secret has leaked anywhere.
Approach: Review every IAM role policy and the boundary; gitleaks over the whole Git history; check images for secrets and run Trivy on the PROD tags; confirm only 80/443 are open and S3 buckets block public access.
Done when: The review notes are recorded, gitleaks finds nothing in history, and Trivy shows no fixable HIGH/CRITICAL in PROD images.
```

### Story 3 — The daily business report can be trusted · #661192

`Story 3 · parent: Epic 4 · 22 Dec`

```text
Goal: The client believes the report: it runs every day, tells us when it fails, can be re-run without duplicates and can be rebuilt from raw (must-have 8).
Approach: Prove each promise from the data guideline once, with evidence.
Done when: Run history shows several days in a row, and all proofs below are recorded.
```

#### Task 1 — Prove failure alerts, re-runs and backfills · #661193

`Task 1 · parent: Epic 4 › Story 3 · 22 Dec → 22 Dec · 2 h`

```text
Goal: Show that bad data or a failed run is reported and that any day can be run again safely.
Approach: Feed a day with a broken file (e.g. a negative amount) → the check fails, gold is not updated, the failure email arrives. Run the same day twice → numbers unchanged. Run a past day by date (backfill).
Done when: The failure email, the identical numbers and the backfilled day are recorded.
```

#### Task 2 — Rebuild silver and gold from raw and finish the dashboard · #661194

`Task 2 · parent: Epic 4 › Story 3 · 22 Dec → 22 Dec · 2 h`

```text
Goal: Prove raw data is enough to rebuild every report, and give the client a clear dashboard.
Approach: Drop the silver and gold tables, rerun the job for every day kept in raw, compare with the numbers before. Finish the AI/BI dashboard (tickets and revenue per movie, occupancy per show, daily KPIs). Write the data job section of the runbook: re-run, backfill, fix a failed day.
Done when: The rebuilt report matches the earlier numbers and the dashboard shows today's data.
```

### Story 4 — Cost is known and the handover documents are ready · #661195

`Story 4 · parent: Epic 4 · 23 Dec → 24 Dec`

```text
Goal: The client knows what the platform costs, and another engineer can run, fix and rebuild it without me (must-haves 9 and 10).
Approach: Cost report from Cost Explorer, then the handover documents in docs/ under the guideline names.
Done when: All documents below are pushed and linked from the checkpoint 4 evidence page.
```

#### Task 1 — Write the cost report · #661196

`Task 1 · parent: Epic 4 › Story 4 · 23 Dec → 23 Dec · 1 h`

```text
Goal: Cost known now and per month, and how it is kept low.
Approach: Cost Explorer filtered by tag Owner = trainee-30246: cost so far by service, projected month (running hours × rates), the savings from scheduled stop, gp3 sizing and no NAT/LB.
Done when: docs/08-cost-report.md shows actual and monthly cost with a screenshot reference, and the plan to destroy everything at handover.
```

#### Task 2 — Write the operations runbook · #661197

`Task 2 · parent: Epic 4 › Story 4 · 23 Dec → 23 Dec · 2 h`

```text
Goal: Another engineer can operate the platform day to day.
Approach: docs/06-runbook.md: access (SSM session and port forwarding), start/stop, find the public IP, deploy and roll back, rebuild, read dashboards and logs, answer each alert, service level and how it is measured, rotate a secret, re-run or backfill the data job.
Done when: Every alert rule links to a runbook section, and the steps were followed once to check them.
```

#### Task 3 — Write the recovery plan and test report · #661198

`Task 3 · parent: Epic 4 › Story 4 · 24 Dec → 24 Dec · 2 h`

```text
Goal: The client knows how each failure is recovered, how long it takes and how much data could be lost.
Approach: docs/07-recovery.md: backup and restore procedure, recovery plan per scenario (pod, database, queue, server, full rebuild, bad release) with steps, RTO and RPO; test report from the W4 drills and failure tests with measured times.
Done when: docs/07-recovery.md is pushed with measured RTO/RPO.
```

#### Task 4 — Finish the technical specification, decision records and checkpoint 4 evidence · #661199

`Task 4 · parent: Epic 4 › Story 4 · 24 Dec → 24 Dec · 3 h`

```text
Goal: The documents describe what was actually built, and Checkpoint 4 can be checked from one page.
Approach: Update docs/04-technical-specification.md to the final design and versions, close every Proposed ADR in docs/adr/ (Accepted or Superseded), update the architecture diagram, write the checkpoint 4 evidence page.
Done when: No Proposed ADR is left, the final Technical Specification matches PROD, and the evidence page is in Redmine.
```

### Story 5 — The final release is frozen and declared · #661200

`Story 5 · parent: Epic 4 · 24 Dec`

```text
Goal: The client knows exactly what is in PROD, how well it works, what it costs and what is still open, and nothing changes after the freeze. Moved here from W5 because the final freeze is now 24 Dec, 17:00.
Approach: Re-check every must-have, then tag and declare, all before 17:00.
Done when: v1.0.0 is tagged and the release declaration is submitted on Redmine by 24 Dec, 17:00, and the server is stopped before 25 Dec.
```

#### Task 1 — Re-check every must-have in PROD and fix what broke · #661201

`Task 1 · parent: Epic 4 › Story 5 · 24 Dec → 24 Dec · 1 h`

```text
Goal: Everything shown at the checkpoints still works at the freeze.
Approach: No new features. Run through must-haves 1–10 in PROD against the BRD acceptance checks; fix small breaks or record them as known issues; remove unused files.
Done when: Every must-have check passes or is listed as a known issue in the release declaration.
```

#### Task 2 — Tag v1.0.0 and write the release declaration · #661202

`Task 2 · parent: Epic 4 › Story 5 · 24 Dec → 24 Dec · 2 h`

```text
Goal: Freeze what is delivered and state it honestly.
Approach: docs/09-release-declaration.md: image tags running in PROD per service, chart and tool versions, measured SLO, RTO/RPO, cost, known issues and limits (single node, self-signed certificate, mock payment). Commit it, then tag v1.0.0 on main and push the tag. Submit the declaration on Redmine.
Done when: The tag is pushed and the declaration is in the repository and on Redmine before 17:00.
```

---

## Epic 5 — W5 Present and hand over · #661203

`Epic 5 · 28 Dec (or 29 Dec, by the presentation order)`

```text
Goal: Present the frozen release live to the client, and leave nothing billable on AWS.
Approach: Present with live demo and live destroy, then clean-up proof and reflection the same day. No change to the repository after the freeze.
Done when: The presentation is given, AWS is empty with proof on Redmine, the reflection is written, and all tickets and time logs are closed. The Story below is closed.
```

### Story 1 — The platform is handed over and removed · #661204

`Story 1 · parent: Epic 5 · 28 Dec`

```text
Goal: The client sees the finished platform live, and the AWS account is left clean.
Approach: Platform running before the slot, present, start terraform destroy live, then prove clean-up and close the project.
Done when: Both Tasks below are closed.
```

#### Task 1 — Present the platform and start the destroy live · #661206

`Task 1 · parent: Epic 5 › Story 1 · 28 Dec → 28 Dec · 1 h`

```text
Goal: Hand the platform over in the final meeting.
Approach: Platform running before the slot; live demo (app, a change going to PROD, health and an alert, one recovery), questions, then start terraform destroy at the end.
Done when: The presentation is given and the destroy is running.
```

#### Task 2 — Prove nothing billable is left and close the project · #661207

`Task 2 · parent: Epic 5 › Story 1 · 28 Dec → 28 Dec · 2 h`

```text
Goal: No cost continues after the engagement, and the project record is complete.
Approach: Check EC2, EBS volumes and snapshots, S3 buckets, ECR, CloudWatch log groups, SSM parameters, SNS and schedules with the Owner tag and in Cost Explorer; post the proof. Write the reflection (what went well, what I would change, the hardest problem I solved). Close tickets and complete time logs.
Done when: The clean-up proof and reflection are on Redmine the same day, and every ticket is closed with time logged.
```

# Matinee — Redmine Plan

Version 1.0, Checkpoint 1 (Fri 4 Dec 2026). Project `YSD_B6_DevOps_Final_Project_trainee-30246`. One Epic per week, Stories = results the client can see, Tasks = one day or less.

How to use this page:

- Every ticket below has a description block (Goal / Approach / Done when). Copy the block into the ticket's **Description**; it is plain text, so it pastes the same way in Textile or Markdown.
- Numbering is by position only: Epic 1–5 (one per week), then Story 1, 2, … inside each Epic and Task 1, 2, … inside each Story. Numbers restart under every parent, so "Epic 2 › Story 1 › Task 3" names exactly one ticket. Write the real Redmine ticket id next to the heading once the ticket exists.
- Some Epic 1 tickets already exist in Redmine: add the description to those and keep your own estimates and spent time. Create the rest.
- Set Assignee = yourself, Priority = Normal, and the start/due dates and estimate shown. Re-plan openly if a date moves.
- Fill **AI Contributed Hour** honestly on every task where an AI tool did part of the work.
- Epic subjects follow `W<n> <goal>` (e.g. `W1 Plan the engagement and run the application locally`, no dot after W1). Epic 1 ends on 04 Dec, at Checkpoint 1.

## Overview

| Epic | Week goal | Dates | Stories | Tasks | Estimate |
|---|---|---|---|---|---|
| 1 | W1 Plan the engagement and run the application locally | 1–4 Dec | 4 | 17 | 16 h for Stories 2–4 (Story 1 and Story 2 Task 1 keep their own estimates) |
| 2 | W2 Put the platform live in DEV and PROD | 7–11 Dec | 3 | 10 | 41 h |
| 3 | W3 Ship changes safely and see the platform's health | 14, 15, 17, 18 Dec | 4 | 11 | 32 h |
| 4 | W4 Make the platform ready for handover | 21–24 Dec | 4 | 11 | 30 h |
| 5 | W5 Freeze, present and hand over | 28–30 Dec | 2 | 6 | 18 h |

---

## Epic 1 — W1 Plan the engagement and run the application locally

`Epic 1 · 01 Dec → 04 Dec`

```text
Goal: The client approves the plan at Checkpoint 1, and the application runs on my machine.
Approach: Write my own minimal cinema booking app (six services, two kinds of data store, a background job, three languages), put each component in a container and run the whole app locally with docker compose. Then write the BRD, WBS, Project Plan and Technical Specification v1, build the Redmine plan for all weeks, and prove early that my AWS access and the Databricks data path work.
Done when: At Checkpoint 1 (Fri 4 Dec) the app is shown working locally end to end, the four documents and the Redmine plan are linked from the evidence page, and the AWS and Databricks spikes have evidence. All Stories below are closed.
```

### Story 1 — Build the application

`Story 1 · parent: Epic 1 · 01 Dec → 02 Dec`

```text
Goal: A small but real cinema booking product exists that meets the handbook's application rules, so the platform has something real to run.
Approach: Six services with one business job each (frontend, user, catalog, booking, payment, notification) plus a data generator, written in Go, Node.js/TypeScript and Python. PostgreSQL, MongoDB, Redis and RabbitMQ as data stores. Every service follows the same conventions: port 8080, /healthz, /readyz, /metrics, JSON logs, X-Request-ID, config from env, graceful shutdown, unit tests. Contracts are written in docs/ARCHITECTURE.md first.
Done when: All eight Tasks below are closed: every service's tests and linter pass and its README walkthrough has been run against the other services.
```

#### Task 1 — Create all service skeletons

`Task 1 · parent: Epic 1 › Story 1 · 02 Dec`

```text
Goal: Every service starts with the same production basics before any business code is written.
Approach: One folder per service under services/. Each skeleton has an HTTP server on 8080, /healthz, /readyz, /metrics (Prometheus format), JSON request logs with X-Request-ID, env-only config, graceful SIGTERM, one unit test and the language's linter. Root .gitignore added. No Docker, Kubernetes, Terraform or pipeline files in this first commit.
Done when: All six skeletons start locally and answer /healthz, /readyz and /metrics; every test and linter passes; the first commit contains application code only.
```

#### Task 2 — Implement the user service

`Task 2 · parent: Epic 1 › Story 1 · 02 Dec`

```text
Goal: Customers can register and log in, and other services can trust who the caller is without asking user-svc on every request.
Approach: Go service with POST /api/users/register, POST /api/users/login and GET /api/users/me. Passwords stored as bcrypt hashes in its own PostgreSQL database (users). Login issues an RS256 JWT (60 min) signed with a private key that only user-svc has. Table created at startup from an embedded idempotent schema.sql (ADR-035). /readyz checks the database.
Done when: Unit tests pass, go vet and gofmt are clean, and register → login → /me works against a real PostgreSQL.
```

#### Task 3 — Implement the catalog service

`Task 3 · parent: Epic 1 › Story 1 · 02 Dec`

```text
Goal: Customers and booking-svc can read movies, halls and shows with times, prices and seat layout.
Approach: Node.js 24 + TypeScript (Fastify) service with five public read-only endpoints under /api/catalog, MongoDB database catalog. Show dates are days in Asia/Dhaka. Indexes created at startup. npm run seed loads movies, halls and the next 7 days of shows with stable ids and upserts, so it can run every day safely (ADR-036). No JWT (ADR-037).
Done when: 34 tests pass, ESLint and tsc are clean, the seed loads data, and the endpoints return the seeded movies and shows from a real MongoDB.
```

#### Task 4 — Implement the payment service

`Task 4 · parent: Epic 1 › Story 1 · 02 Dec`

```text
Goal: Booking has a real payment step with a failure path, without any external payment provider.
Approach: Python 3.14 FastAPI service, internal only. POST /payments approves every card except the test card 4000000000000002 (declined). The idempotency key (= booking id) is UNIQUE in its own PostgreSQL database (payments), so a retried call returns the stored result and never charges twice. Only the last 4 card digits are stored; the number is never logged.
Done when: Tests prove approve, decline and idempotency (same key → same result, one row); ruff is clean; the service works against a real PostgreSQL.
```

#### Task 5 — Implement the booking service

`Task 5 · parent: Epic 1 › Story 1 · 02 Dec`

```text
Goal: Customers can see the seat map, hold seats for 5 minutes, pay and get a confirmed booking, with no seat ever sold twice.
Approach: Go service. Seat map = hall layout from catalog-svc minus booked seats (PostgreSQL bookings) minus held seats (Redis). Holds use Redis SET NX EX 300 per seat, all or nothing. Booking calls payment-svc with the booking id as idempotency key (2 s timeout, 1 retry). UNIQUE(show_id, seat_id) is the final guard. The booking.confirmed event goes to RabbitMQ through a transactional outbox, so no event is lost when RabbitMQ is down (ADR-038). Fix included: a seat that is already booked can no longer be held.
Done when: Unit and integration tests pass (20 concurrent holds → 1 winner; second booking of a seat refused; booked seat cannot be held); go vet and gofmt clean; the README walkthrough shows a confirmed booking and its event in RabbitMQ, also after RabbitMQ was stopped and restarted.
```

#### Task 6 — Implement the notification service

`Task 6 · parent: Epic 1 › Story 1 · 02 Dec`

```text
Goal: The customer gets an e-ticket after a booking, in the background, without slowing or failing the booking.
Approach: Python 3.14 consumer (pika) of booking.confirmed from a quorum queue with a dead-letter queue and a delivery limit (ADR-040). Manual ack, prefetch 1, duplicate events ignored by eventId. Sends the e-ticket by SMTP (Mailpit in DEV) or logs it when no SMTP host is set (PROD). Email addresses masked in logs. Health and metrics on a side thread.
Done when: 28 unit and 3 integration tests pass, ruff is clean, and the walkthrough shows: e-ticket in Mailpit; messages wait while the consumer is stopped and are sent after restart; a message that keeps failing ends in the DLQ after 6 attempts.
```

#### Task 7 — Implement the frontend service

`Task 7 · parent: Epic 1 › Story 1 · 02 Dec`

```text
Goal: Customers can book a ticket in the browser from start to finish.
Approach: React + Vite single-page app, relative /api/... calls through the gateway, a new X-Request-ID per call shown in error messages. Pages: movies, movie with day picker, seat map, login/register, checkout with countdown, confirmation, my bookings. Token in sessionStorage with auto-logout at expiry (ADR-041). Each error code has a clear message and next action.
Done when: 39 Vitest tests pass, ESLint and tsc are clean, vite build succeeds, and the full flow (browse → seats → login → hold → pay → confirmation → my bookings, plus a declined card) works against the running services.
```

#### Task 8 — Implement the data generator

`Task 8 · parent: Epic 1 › Story 1 · 02 Dec`

```text
Goal: The platform has realistic daily bookings to measure, alert on and report on, without real customers.
Approach: Python CLI (standard library only) that uses the public API like a customer: registers users, picks a show and adjacent free seats, holds them, then pays (most), declines (~5 %) or abandons (~10 %). User-Agent matinee-data-generator plus a fresh X-Request-ID on each call (ADR-026). Exits 1 only when most calls fail. Later runs as a CronJob.
Done when: 43 unit tests and 1 integration test pass, ruff is clean, and a run against the stack creates confirmed bookings that appear in the seat map and as e-tickets in Mailpit; the same SEED repeats the same choices.
```

### Story 2 — Run and test the application

`Story 2 · parent: Epic 1 · 03 Dec → 04 Dec`

```text
Goal: The whole application runs on my machine in containers, the way it will later run on Kubernetes.
Approach: One hardened image per component and a docker compose stack with all data stores, a Traefik gateway that mirrors the future HTTPRoutes, and no secret in any committed file. Then walk through the real booking flow in the browser.
Done when: Both Tasks below are closed and the flow works through http://localhost:8000.
```

#### Task 1 — Write the Dockerfiles for every service

`Task 1 · parent: Epic 1 › Story 2 · 03 Dec`

```text
Goal: Every component has a small, secure, pinned image, and the whole app starts with one command.
Approach: Multi-stage Dockerfile and .dockerignore per component; non-root users, read-only root filesystem, pinned base images (Go on distroless by digest, Node alpine, Python slim with constraints.txt, nginx-unprivileged for the frontend); HEALTHCHECK on /readyz (ADR-042, ADR-043). docker-compose.yml with PostgreSQL (one login per database), MongoDB, Redis, RabbitMQ with its topology import, Mailpit and Traefik. Passwords only in a git-ignored .env made by scripts/new-local-secrets.ps1.
Done when: All 7 images build; all containers are healthy; register, hold, book, decline and e-ticket work through http://localhost:8000; every app container runs as non-root and cannot write to /.
```

#### Task 2 — Walk through the booking flow in the browser and record the steps

`Task 2 · parent: Epic 1 › Story 2 · 04 Dec → 04 Dec · 1 h`

```text
Goal: I have seen the application work as a customer sees it, and anyone can repeat the run from my notes.
Approach: Start the compose stack, open http://localhost:8000, book a ticket (movie → show → seats → login → pay), try the declined test card, check my bookings and the e-ticket in Mailpit (http://localhost:8025). Note anything that looks wrong as a Bug.
Done when: The full flow works in the browser and the steps are recorded in the root README (Run locally); any problem found is raised as a Bug.
```

### Story 3 — Write the plan and get it approved

`Story 3 · parent: Epic 1 · 04 Dec`

```text
Goal: The client knows what I will deliver, how and when, and approves it at Checkpoint 1.
Approach: Write the four planning documents in deliverables/ from the design in docs/ARCHITECTURE.md and docs/DECISIONS.md, build the Redmine plan for every week, and put an evidence page in Redmine before the checkpoint.
Done when: BRD, WBS, Project Plan, Technical Specification v1 and the architecture diagram v1 are in the repository, the Redmine plan W1–W5 exists, and the evidence page links them all.
```

#### Task 1 — Write the BRD and scope

`Task 1 · parent: Epic 1 › Story 3 · 04 Dec → 04 Dec · 1.5 h`

```text
Goal: The client's needs, the scope and how each must-have will be accepted are written down and agreed.
Approach: Write deliverables/BRD.md: background, business goals, scope in and out, stakeholders, the 10 must-haves as business requirements with an acceptance check and checkpoint, constraints, assumptions and success measures.
Done when: BRD.md is pushed and every must-have 1–10 has an acceptance check and a checkpoint date.
```

#### Task 2 — Write the WBS and the project plan

`Task 2 · parent: Epic 1 › Story 3 · 04 Dec → 04 Dec · 2.5 h`

```text
Goal: The work is broken into deliverables and scheduled against the four checkpoints.
Approach: Write deliverables/WBS.md (12 work packages, each mapped to a must-have and a week) and deliverables/PROJECT_PLAN.md (milestones, Gantt, proof per must-have, tool choices with ADRs, risks, cost estimate, engineering standards, daily routine).
Done when: Both files are pushed; every WBS package maps to a week; holidays (16 and 25 Dec) are excluded from the schedule.
```

#### Task 3 — Write the Technical Specification v1 and draw the architecture diagram v1

`Task 3 · parent: Epic 1 › Story 3 · 04 Dec → 04 Dec · 3 h`

```text
Goal: The client can see the initial design of DEV and PROD before I build it, in words and in one picture.
Approach: Write deliverables/TECH_SPEC_v1.md: DEV on a Vagrant VM with k3s and Jenkins, PROD on one EC2 t3a.medium with k3s built by Terraform, Argo CD in both, Argo Rollouts, Traefik Gateway API, ECR, secrets, monitoring, backups, security, data flow, naming and tags, capacity, open items. Draw the architecture diagram v1 in draw.io: the laptop with the DEV VM (Jenkins + k3s), GitHub, the AWS PROD server and its services, Databricks, and the numbered delivery flow. Export it as deliverables/architecture-v1.png, embed it at the top of the specification, and keep architecture-v1.drawio next to it as the editable source.
Done when: TECH_SPEC_v1.md, architecture-v1.png and architecture-v1.drawio are pushed, the diagram shows on GitHub, the .drawio opens in draw.io, and both follow the AWS rules (one t3a.medium, gp3 ≤ 30 GB, no NAT/EIP/LB, names and 5 tags) and list the open items.
```

#### Task 4 — Build the Redmine plan and the checkpoint 1 evidence page

`Task 4 · parent: Epic 1 › Story 3 · 04 Dec → 04 Dec · 2 h`

```text
Goal: The client can follow my plan week by week in Redmine and check Checkpoint 1 from one page.
Approach: Create Epics W2–W5 with their Stories and Tasks from deliverables/REDMINE_PLAN.md (dates, estimates, descriptions); add descriptions to the existing W1 tickets. Write a wiki evidence page linking the app run, the four documents, the spikes and the repository.
Done when: Every Epic has Stories and Tasks with dates and estimates, nothing floats without a parent, and the evidence page is published before the checkpoint.
```

### Story 4 — Prove AWS and Databricks access

`Story 4 · parent: Epic 1 · 04 Dec`

```text
Goal: The risky outside dependencies (AWS permissions and the Databricks data path) are proven in week 1, so they cannot surprise me late.
Approach: Set up my AWS access safely and fix the region. Generate real booking data with the running app, export it to a CSV in the shape of the daily export, and load it into a Databricks volume and a table with a job. Terraform and the S3 buckets move to W2 (Epic 2 › Story 2 › Task 1), so I can learn Terraform first and explain every line; the S3 step of the data path is added then.
Done when: All three Tasks below are closed with evidence.
```

#### Task 1 — Set up AWS access and choose the region

`Task 1 · parent: Epic 1 › Story 4 · 04 Dec → 04 Dec · 1 h`

```text
Goal: I can use AWS from the command line safely, in one fixed region.
Approach: Create a new access key for my IAM user, turn on MFA, configure the AWS CLI profile on my laptop (key never in the repo). Choose the region (us-east-1, the cheapest) and accept ADR-032.
Done when: aws sts get-caller-identity shows my user, MFA is on, and ADR-032 is Accepted with the region.
```

#### Task 2 — Generate real booking data with the app and export it to CSV

`Task 2 · parent: Epic 1 › Story 4 · 04 Dec → 04 Dec · 2 h`

```text
Goal: Real data made by the running app, in the same shape the daily export will have later.
Approach: Start the app with docker compose up, then run the data generator through the API (docker compose --profile tools run --rm data-generator, e.g. BOOKINGS=50). Export the bookings table with the read-only etl_reader login (psql \copy ... WITH CSV HEADER) to bookings/date=YYYY-MM-DD/bookings.csv in a folder outside the repository.
Done when: The CSV has a header and the same number of rows as SELECT count(*) FROM bookings; no data file is committed.
```

#### Task 3 — Create the Databricks account and load the CSV into a volume and a table

`Task 3 · parent: Epic 1 › Story 4 · 04 Dec → 04 Dec · 3 h`

```text
Goal: Prove the Databricks half of the data path once (CSV → volume → job → table), as the data guideline asks for week 1.
Approach: Create a Databricks Free Edition account with my own email and a token (kept only on my laptop, later in SSM). Create a Unity Catalog volume in workspace.default and upload the CSV to bookings/date=YYYY-MM-DD/ with the Databricks CLI (databricks fs cp) or the UI. A small notebook job reads it into a table; run it once.
Done when: The file is in the volume, the job run succeeds and the table shows the same row count as the CSV; no token is in the repository.
```

---

## Epic 2 — W2 Put the platform live in DEV and PROD

`Epic 2 · 07 Dec → 11 Dec`

```text
Goal: The application runs in DEV (VM on my laptop) and in PROD (AWS), both built only from code, every service in containers on Kubernetes (must-haves 1–3).
Approach: One bootstrap script installs k3s in both environments. Vagrant builds the DEV VM; Terraform builds the PROD network, server and supporting AWS services. Jenkins on the DEV VM builds the images into ECR; Argo CD in each cluster deploys the Kustomize manifests from Git.
Done when: At Checkpoint 2 (Fri 11 Dec) the app works at http://matinee.local and https://<public-ip>/, both environments are rebuilt from code in front of the client, and every AWS resource has the right name and 5 tags. All Stories below are closed.
```

### Story 1 — DEV cluster runs on a VM built from code

`Story 1 · parent: Epic 2 · 07 Dec → 08 Dec`

```text
Goal: A DEV Kubernetes cluster that anyone can rebuild from the repository with one command.
Approach: Shared install-k3s.sh, a Vagrantfile that runs it, and the data stores as StatefulSets.
Done when: vagrant destroy -f && vagrant up gives a running k3s with PostgreSQL, MongoDB, Redis and RabbitMQ ready.
```

#### Task 1 — Write the shared k3s install script with the Gateway API

`Task 1 · parent: Epic 2 › Story 1 · 07 Dec → 07 Dec · 4 h`

```text
Goal: DEV and PROD get the same Kubernetes, installed the same way (ADR-012).
Approach: infra/bootstrap/install-k3s.sh: pinned k3s version, idempotent, parameters for DEV/PROD. Writes the Traefik HelmChartConfig that turns on the Gateway API provider and turns off the chart's default Gateway; makes sure the Gateway API CRDs exist; in PROD creates the self-signed matinee-tls Secret and the HTTP → HTTPS redirect.
Done when: Running the script twice on a fresh Ubuntu 24.04 machine gives a Ready node and a GatewayClass traefik, with no error on the second run.
```

#### Task 2 — Build the DEV VM from a Vagrantfile

`Task 2 · parent: Epic 2 › Story 1 · 07 Dec → 07 Dec · 4 h`

```text
Goal: DEV is a real virtual machine defined in code (must-haves 1 and 2).
Approach: infra/dev-vm/Vagrantfile: Ubuntu 24.04, VirtualBox, 4 vCPU, 10 GiB, private IP 192.168.56.10, provisioned by install-k3s.sh. Add matinee.local names to the Windows hosts file. Check VirtualBox speed on top of Hyper-V (fallback: Hyper-V provider, ADR-010).
Done when: vagrant up from an empty state gives a Ready k3s node reachable at 192.168.56.10, and kubectl works from the laptop.
```

#### Task 3 — Run the data stores as StatefulSets in DEV

`Task 3 · parent: Epic 2 › Story 1 · 08 Dec → 08 Dec · 5 h`

```text
Goal: PostgreSQL, MongoDB, Redis and RabbitMQ run inside Kubernetes with their data on persistent volumes (ADR-013).
Approach: Own StatefulSets with pinned official images in namespace data under deploy/platform/. Reuse the existing init files as ConfigMaps: init-databases.sh (one login per database), init-catalog-user.js, and the RabbitMQ definitions import run as a Job before booking-svc. Resource requests and limits from the memory budget.
Done when: All four pods are Ready, the databases and logins exist, the RabbitMQ queues exist, and data survives deleting a pod.
```

### Story 2 — PROD infrastructure is built from code on AWS

`Story 2 · parent: Epic 2 · 08 Dec → 09 Dec`

```text
Goal: Everything PROD needs on AWS exists only because Terraform created it.
Approach: Terraform prod stack in infra/terraform/prod with S3 state, split into network, compute, IAM, storage and scheduling files; 5 tags through default_tags; names trainee-30246-matinee-*.
Done when: terraform apply creates the whole PROD side and terraform plan afterwards shows no changes; nothing was made in the console.
```

#### Task 1 — Create the state and data buckets, the network and the security group with Terraform

`Task 1 · parent: Epic 2 › Story 2 · 08 Dec → 08 Dec · 4 h`

```text
Goal: Terraform state lives in S3, the raw-data bucket exists, and a private-by-default network has only the web ports open (ADR-014, ADR-029). Moved here from W1.
Approach: First a small state-bootstrap stack (local state) creates trainee-30246-matinee-s3-iac-state (versioned, SSE-S3, public access blocked) and trainee-30246-matinee-s3-data-raw (the same settings), which must survive a rebuild of prod. Then the prod stack, with its state in that bucket (native S3 locking): VPC in the assigned CIDR, one public subnet, internet gateway, route table, free S3 gateway endpoint. Security group trainee-30246-matinee-sg-app: inbound 80 and 443 only (no 22, no 6443), outbound all. Push the W1 CSV to data-raw once with aws s3 cp to complete the data path.
Done when: Both buckets and the network exist with the right names and 5 tags; the prod state file is in the state bucket; the SG has only 80 and 443 inbound; terraform plan shows no changes.
```

#### Task 2 — Create the server, volumes and IAM roles with Terraform

`Task 2 · parent: Epic 2 › Story 2 · 09 Dec → 09 Dec · 4 h`

```text
Goal: The PROD server comes up by itself with k3s installed and only the access it needs.
Approach: EC2 t3a.medium, Ubuntu 24.04, IMDSv2 required (hop limit 2), CPU credits standard, gp3 root + data volume (≤ 30 GB total, ADR-033), user-data runs install-k3s.sh and writes the public IP to SSM. Roles ec2, export, ci and scheduler with the boundary and least privilege; check that the boundary allows sts:AssumeRole from role-ec2 into role-export (ADR-031). Admin access by SSM Session Manager only.
Done when: The instance is running, an SSM session opens, kubectl get nodes shows Ready, every role carries the boundary and 5 tags, and the AssumeRole result is recorded in ADR-031.
```

#### Task 3 — Create ECR, S3, SSM, SNS and the start/stop schedule with Terraform

`Task 3 · parent: Epic 2 › Story 2 · 09 Dec → 09 Dec · 4 h`

```text
Goal: The supporting AWS services exist from code, and the server only runs in working hours (must-have 9).
Approach: One ECR repository per component (immutable tags, scan on push); backup bucket with 14-day lifecycle; SSM SecureString parameters for the app secrets (values set outside Git); SNS topic trainee-30246-matinee-sns-alerts with my email; EventBridge Scheduler start 09:00 / stop 19:00 Asia/Dhaka Mon–Fri.
Done when: All resources exist with names and tags, the SNS subscription is confirmed, and the schedule has stopped and started the server once on its own.
```

### Story 3 — Every service runs on Kubernetes, deployed by Argo CD

`Story 3 · parent: Epic 2 · 10 Dec → 11 Dec`

```text
Goal: The application runs in both clusters, deployed from Git, from images built by Jenkins.
Approach: Jenkins on the DEV VM builds and pushes the images, Kustomize describes each service, secret controllers supply passwords, Argo CD keeps each cluster equal to Git.
Done when: Argo CD shows every app Synced and Healthy in DEV and PROD, and a booking works in both environments.
```

#### Task 1 — Run Jenkins on the DEV VM and push every image to ECR

`Task 1 · parent: Epic 2 › Story 3 · 10 Dec → 10 Dec · 4 h`

```text
Goal: Images are built by CI, not by hand on my laptop (ADR-015).
Approach: ci/jenkins/: Jenkins in Docker Compose on the VM, configured as code (JCasC, pinned plugins), polling GitHub. A first job builds every component and pushes trainee-30246-matinee-ecr-<component>:<git-sha> using role-ci (ECR push only). A small job refreshes the ECR pull secret for DEV.
Done when: Jenkins comes up configured from the repo after a container restart, and every image tag is in ECR.
```

#### Task 2 — Write the Kustomize manifests and HTTPRoutes for every service

`Task 2 · parent: Epic 2 › Story 3 · 10 Dec → 10 Dec · 4 h`

```text
Goal: Each service is described once and configured per environment (ADR-018, ADR-034).
Approach: deploy/apps/<service>/base (workload, Services, HTTPRoute for public services, ConfigMap) and overlays/dev and overlays/prod (image tag, replicas, URLs). Probes, requests/limits, non-root, read-only root FS. matinee-gateway Gateway in deploy/platform/gateway. CronJobs for the catalog seed and the data generator.
Done when: kustomize build works for every overlay, and applying DEV gives running pods and a working app at http://matinee.local.
```

#### Task 3 — Install Argo CD and the secret controllers in DEV and PROD

`Task 3 · parent: Epic 2 › Story 3 · 11 Dec → 11 Dec · 5 h`

```text
Goal: Both clusters deploy themselves from Git, and no secret is in Git in plain text (ADR-016, ADR-020).
Approach: Argo CD (trimmed, pinned chart) in each cluster with an app-of-apps root in deploy/argocd/dev and deploy/argocd/prod, auto-sync with self-heal and prune. DEV: Sealed Secrets controller and sealed secrets in Git. PROD: External Secrets Operator reading SSM with the instance role. Same Secret names and keys in both.
Done when: Argo CD shows every app Synced and Healthy in both clusters, and the app works at https://<public-ip>/ in PROD.
```

#### Task 4 — Prove both environments rebuild from code and prepare the checkpoint 2 evidence

`Task 4 · parent: Epic 2 › Story 3 · 11 Dec → 11 Dec · 3 h`

```text
Goal: Show that nothing depends on manual steps (must-have 2), and that PROD fits its memory budget.
Approach: vagrant destroy/up and terraform destroy/apply, time both, check the app afterwards. Measure memory on PROD (kubectl top) against the budget in the Technical Specification. Write the checkpoint 2 evidence page.
Done when: Both rebuilds end with a working app, the times and memory numbers are recorded, and the evidence page is in Redmine.
```

---

## Epic 3 — W3 Ship changes safely and see the platform's health

`Epic 3 · 14 Dec → 18 Dec (no work 16 Dec)`

```text
Goal: A change reaches PROD automatically and safely, and every service's health is visible with alerts (must-haves 4–5). The daily data flow starts so history builds up for Checkpoint 4.
Approach: One shared Jenkins pipeline with tests and security checks, promotion of the same image from DEV to PROD with approval, Argo Rollouts canary with automatic rollback, Prometheus/Grafana/Alertmanager with SLOs, logs in CloudWatch, and the daily export to Databricks.
Done when: At Checkpoint 3 (Fri 18 Dec) a commit is shown travelling to PROD, a bad release is rolled back without downtime, an alert email arrives when a service breaks, and the SLOs are measured. All Stories below are closed.
```

### Story 1 — A change reaches PROD automatically and safely

`Story 1 · parent: Epic 3 · 14 Dec → 17 Dec`

```text
Goal: Releasing is boring: tested, security-checked, the same build as DEV, with my approval as the only manual step (must-have 4).
Approach: Shared pipeline → ECR → tag commit to DEV → smoke tests → approval → same tag to PROD → canary with analysis.
Done when: One code change is shown going to PROD through the pipeline, and a bad release is rolled back automatically.
```

#### Task 1 — Write the shared Jenkins pipeline with tests and security checks

`Task 1 · parent: Epic 3 › Story 1 · 14 Dec → 14 Dec · 5 h`

```text
Goal: Every change is checked before it can become an image.
Approach: ci/pipelines/ shared pipeline + a thin Jenkinsfile per service. Builds only the service whose files changed; deploy-only commits trigger nothing. Steps: lint → unit tests → gitleaks → Semgrep → docker build → Trivy (fail on fixable HIGH/CRITICAL) → push to ECR on main only.
Done when: A pull request runs the checks for its service only; a planted test secret or failing test stops the pipeline; a merge pushes the image.
```

#### Task 2 — Promote the same image from DEV to PROD with approval

`Task 2 · parent: Epic 3 › Story 1 · 15 Dec → 15 Dec · 4 h`

```text
Goal: PROD runs exactly the build that passed DEV, and only after my approval (ADR-019).
Approach: After the push, Jenkins commits the tag to overlays/dev (deploy(dev): … refs #ticket), waits for Argo CD DEV to be healthy, runs smoke tests, asks "Deploy <service> <sha> to PROD?", then commits the same tag to overlays/prod. Jenkins never touches the PROD cluster directly.
Done when: One change reaches PROD with a single Proceed click, and Git history shows the dev and prod commits with the same tag.
```

#### Task 3 — Release with an Argo Rollouts canary and automatic analysis

`Task 3 · parent: Epic 3 › Story 1 · 15 Dec → 15 Dec · 4 h`

```text
Goal: A new version gets a small share of traffic first and is promoted only if it behaves (ADR-017).
Approach: Install Argo Rollouts (pinned) with the Gateway API plugin. Business services become Rollouts with stable and canary Services: 20 % → 50 % → 100 %, Prometheus analysis on error rate and p95 latency. Public services move HTTPRoute weights; payment and notification use replica-based canary. Argo CD ignores the route weights.
Done when: A good release passes all canary steps by itself in PROD and Argo CD stays Synced.
```

#### Task 4 — Roll back a bad release without downtime

`Task 4 · parent: Epic 3 › Story 1 · 17 Dec → 17 Dec · 2 h`

```text
Goal: Prove that a broken release never takes the app down (must-have 4).
Approach: Release a deliberately broken version (e.g. returns 500 on one route) while the data generator sends traffic. Watch the analysis fail and the canary abort, then git revert the prod commit so Git matches the cluster.
Done when: The rollout aborts by itself, traffic returns to the stable version, and the booking API keeps answering during the whole test.
```

### Story 2 — Every service's health is visible

`Story 2 · parent: Epic 3 · 14 Dec → 17 Dec`

```text
Goal: Anyone can see at a glance whether each service is healthy (must-have 5).
Approach: Trimmed Prometheus stack with Grafana dashboards, and logs shipped off the server to CloudWatch.
Done when: Grafana shows rate, errors and duration for every service in both clusters, and PROD logs are searchable in CloudWatch.
```

#### Task 1 — Install the monitoring stack and Grafana dashboards

`Task 1 · parent: Epic 3 › Story 2 · 14 Dec → 14 Dec · 3 h`

```text
Goal: Metrics for every service and the server are collected and shown (ADR-021).
Approach: kube-prometheus-stack (pinned, trimmed, 3-day retention) via Argo CD in both clusters; scrape every /metrics; Grafana runs on my laptop (WSL, Docker, ADR-044) with dashboards as code: platform overview, one per service (RED), RabbitMQ queue depth; it reads DEV Prometheus directly and PROD Prometheus through an SSM port forward.
Done when: All targets are up in Prometheus and every dashboard shows live data from the data generator's traffic.
```

#### Task 2 — Ship the logs to CloudWatch with Fluent Bit

`Task 2 · parent: Epic 3 › Story 2 · 17 Dec → 17 Dec · 1 h`

```text
Goal: PROD logs survive a server loss and can be searched in one place.
Approach: Fluent Bit (pinned chart) sends container logs to CloudWatch Logs /trainee-30246/matinee/<service>, 7-day retention set by Terraform, using the instance role.
Done when: A request id from the frontend can be found in the booking-svc log group in CloudWatch.
```

### Story 3 — Alerts fire before customers notice

`Story 3 · parent: Epic 3 · 17 Dec → 18 Dec`

```text
Goal: I am told when something breaks, and the agreed service level is measured (must-have 5).
Approach: Alertmanager to SNS email (PROD) and Mailpit (DEV), SLO burn-rate alerts, and a CloudWatch watchdog for the case where the whole server is down.
Done when: Breaking a service sends an alert email, and the SLO dashboard shows the measured availability and latency.
```

#### Task 1 — Send alerts to SNS email and Mailpit

`Task 1 · parent: Epic 3 › Story 3 · 17 Dec → 17 Dec · 2 h`

```text
Goal: Alerts reach a person, at no extra cost (ADR-022).
Approach: Alertmanager SNS receiver with the instance role in PROD, SMTP to Mailpit in DEV. Rules as code: pod crash-looping, deployment unavailable, DLQ not empty, queue growing, disk > 80 %, memory > 90 %, job failed.
Done when: Scaling booking-svc to zero sends an alert email within minutes, and a resolved message after it comes back.
```

#### Task 2 — Measure the SLOs with burn-rate alerts

`Task 2 · parent: Epic 3 › Story 3 · 18 Dec → 18 Dec · 2 h`

```text
Goal: The client and I agree on a service level and can see whether it is met.
Approach: SLO 1: 99.5 % of booking API requests non-5xx; SLO 2: 95 % under 500 ms; operating hours, 7-day window. Rules generated with Sloth and committed as PrometheusRule; an SLO dashboard in Grafana.
Done when: The SLO dashboard shows current values and error budget, and the burn-rate alerts are loaded.
```

#### Task 3 — Add the CloudWatch watchdog and prepare the checkpoint 3 evidence

`Task 3 · parent: Epic 3 › Story 3 · 18 Dec → 18 Dec · 2 h`

```text
Goal: A dead server is also reported, and Checkpoint 3 can be checked from one page.
Approach: Terraform CloudWatch alarm on StatusCheckFailed with the EC2 recover action and SNS. Write the checkpoint 3 evidence page (pipeline run, canary, rollback, dashboards, alert email, SLO).
Done when: The alarm exists with the right name and tags, and the evidence page is in Redmine.
```

### Story 4 — The daily data flow runs by itself

`Story 4 · parent: Epic 3 · 17 Dec → 18 Dec`

```text
Goal: Every working day, the day's bookings reach a report automatically (must-have 8), starting early enough to show several days by Checkpoint 4.
Approach: Export CronJob → S3 raw → Databricks volume → Databricks job (bronze → silver → gold) defined as an Asset Bundle.
Done when: The scheduled run works on its own for the first day and the gold tables have numbers.
```

#### Task 1 — Export the day's data to S3 and Databricks with a CronJob

`Task 1 · parent: Epic 3 › Story 4 · 17 Dec → 17 Dec · 3 h`

```text
Goal: The day's new and changed bookings and shows are kept raw and sent to Databricks every day (ADR-025).
Approach: data/export Python job as a CronJob at 17:30 Asia/Dhaka, Mon–Fri, with a date parameter: bookings by updated_at via the read-only etl_reader login, shows with capacity from catalog-svc, CSV to s3://trainee-30246-matinee-s3-data-raw/<entity>/date=YYYY-MM-DD/ (never edited), same files to the volume, then run the Databricks job with the date. Uses role-export; token from SSM. DEV writes to MinIO only.
Done when: A run creates the day's files in S3 and in the volume and starts the Databricks job.
```

#### Task 2 — Clean and report the data with a Databricks Asset Bundle

`Task 2 · parent: Epic 3 › Story 4 · 18 Dec → 18 Dec · 4 h`

```text
Goal: Raw files become trusted business numbers in a dashboard, defined as code.
Approach: data/databricks bundle deployed with the Databricks CLI: bronze (as loaded) → silver (types fixed, duplicates removed, MERGE on booking_id, checks: not empty, no duplicates, required fields, sensible values, totals match) → gold (daily_movie_sales, daily_show_occupancy, daily_kpis) → AI/BI dashboard. Failure email on the job.
Done when: The job runs for one day from the export, the checks pass, and the dashboard shows that day's numbers.
```

---

## Epic 4 — W4 Make the platform ready for handover

`Epic 4 · 21 Dec → 24 Dec`

```text
Goal: Data is protected and failures are rehearsed, the platform is secure, the daily report is trusted, the cost is known and the documents let someone else run it (must-haves 6–10).
Approach: Backups and drills, security hardening and review, data-flow proofs, cost report from Cost Explorer, and the handover documents.
Done when: At Checkpoint 4 (Thu 24 Dec) a restore and a recovery are shown with measured RTO/RPO, the security measures and data proofs are shown, and the Operations Runbook, Recovery Plan and Test Report, Cost Report, final Technical Specification and all decision records are linked. All Stories below are closed.
```

### Story 1 — Data is protected and failures are rehearsed

`Story 1 · parent: Epic 4 · 21 Dec → 23 Dec`

```text
Goal: Losing a pod, a database or the whole server does not scare us (must-have 6).
Approach: Daily logical backups and volume snapshots, a timed restore and a timed full rebuild, and a set of failure tests.
Done when: A restore and a full rebuild have been timed, the failure tests are recorded, and RTO and RPO are stated.
```

#### Task 1 — Back up the databases to S3 and snapshot the data volume

`Task 1 · parent: Epic 4 › Story 1 · 21 Dec → 21 Dec · 4 h`

```text
Goal: There is always a recent copy of the data outside the cluster (ADR-023).
Approach: Backup CronJob at 18:30: pg_dump of each database and mongodump to s3://trainee-30246-matinee-s3-backup/<store>/date=YYYY-MM-DD/ (14-day lifecycle). EventBridge Scheduler snapshot of the data volume at 18:45, keep 7 (small prune Lambda), all from Terraform. Alert if the backup job fails.
Done when: The day's dump files are in S3, a snapshot exists with the right name and tags, and old ones are pruned.
```

#### Task 2 — Restore a database and time a full rebuild

`Task 2 · parent: Epic 4 › Story 1 · 22 Dec → 22 Dec · 4 h`

```text
Goal: Prove the backups can actually be used, and measure how long recovery takes.
Approach: Drill 1: drop the bookings database and restore it from S3 into the running cluster. Drill 2: terraform destroy → terraform apply → Argo CD sync → restore all data; time every step.
Done when: Both drills end with the old bookings visible in the app; the measured RTO and RPO are recorded.
```

#### Task 3 — Run the failure tests and record the results

`Task 3 · parent: Epic 4 › Story 1 · 23 Dec → 23 Dec · 3 h`

```text
Goal: Show that the platform recovers from common failures by itself.
Approach: While the data generator runs: delete app pods; kill the PostgreSQL pod; stop notification-svc (bookings continue, messages wait in the queue); kill RabbitMQ; reboot the server. For each: what was seen, alert received, time to recover.
Done when: Every test is in the recovery test report with its result and recovery time.
```

### Story 2 — The platform is secure

`Story 2 · parent: Epic 4 · 21 Dec → 23 Dec`

```text
Goal: No secrets in code or images, only the access each part needs, nothing public that need not be (must-have 7).
Approach: Network and pod restrictions inside the cluster, then a review of IAM, secrets and image scans.
Done when: Both Tasks below are closed and the security section of the final Technical Specification describes what is in place.
```

#### Task 1 — Lock down traffic with NetworkPolicies and Pod Security

`Task 1 · parent: Epic 4 › Story 2 · 21 Dec → 21 Dec · 4 h`

```text
Goal: Each pod can talk only to what it needs.
Approach: Default-deny NetworkPolicies per namespace, then explicit allows (Traefik → public services; booking → catalog, payment, Redis, RabbitMQ, PostgreSQL; payment → PostgreSQL; and so on; Prometheus → /metrics). Pod Security Standard restricted on namespace matinee.
Done when: The app still works end to end, and a test pod cannot reach payment-svc or the databases.
```

#### Task 2 — Review IAM, secrets and image scans

`Task 2 · parent: Epic 4 › Story 2 · 23 Dec → 23 Dec · 2 h`

```text
Goal: Confirm least privilege and that no secret has leaked anywhere.
Approach: Review every IAM role policy and the boundary; gitleaks over the whole Git history; check images for secrets and run Trivy on the PROD tags; confirm only 80/443 are open and S3 buckets block public access.
Done when: The review notes are recorded, gitleaks finds nothing in history, and Trivy shows no fixable HIGH/CRITICAL in PROD images.
```

### Story 3 — The daily business report can be trusted

`Story 3 · parent: Epic 4 · 22 Dec`

```text
Goal: The client believes the report: it runs every day, tells us when it fails, can be re-run without duplicates and can be rebuilt from raw (must-have 8).
Approach: Prove each promise from the data guideline once, with evidence.
Done when: Run history shows several days in a row, and all proofs below are recorded.
```

#### Task 1 — Prove failure alerts, re-runs and backfills

`Task 1 · parent: Epic 4 › Story 3 · 22 Dec → 22 Dec · 2 h`

```text
Goal: Show that bad data or a failed run is reported and that any day can be run again safely.
Approach: Feed a day with a broken file (e.g. a negative amount) → the check fails, gold is not updated, the failure email arrives. Run the same day twice → numbers unchanged. Run a past day by date (backfill).
Done when: The failure email, the identical numbers and the backfilled day are recorded.
```

#### Task 2 — Rebuild silver and gold from raw and finish the dashboard

`Task 2 · parent: Epic 4 › Story 3 · 22 Dec → 22 Dec · 2 h`

```text
Goal: Prove raw data is enough to rebuild every report, and give the client a clear dashboard.
Approach: Drop the silver and gold tables, rerun the job for every day kept in raw, compare with the numbers before. Finish the AI/BI dashboard (tickets and revenue per movie, occupancy per show, daily KPIs). Write a short data runbook: re-run, backfill, fix a failed day.
Done when: The rebuilt report matches the earlier numbers and the dashboard shows today's data.
```

### Story 4 — Cost is known and the handover documents are ready

`Story 4 · parent: Epic 4 · 23 Dec → 24 Dec`

```text
Goal: The client knows what the platform costs, and another engineer can run, fix and rebuild it without me (must-haves 9 and 10).
Approach: Cost report from Cost Explorer, then the handover documents in deliverables/ (runbooks in deliverables/runbooks/).
Done when: All documents below are pushed and linked from the checkpoint 4 evidence page.
```

#### Task 1 — Write the cost report

`Task 1 · parent: Epic 4 › Story 4 · 24 Dec → 24 Dec · 1 h`

```text
Goal: Cost known now and per month, and how it is kept low.
Approach: Cost Explorer filtered by tag Owner = trainee-30246: cost so far by service, projected month (running hours × rates), the savings from scheduled stop, gp3 sizing and no NAT/LB.
Done when: COST_REPORT.md shows actual and monthly cost with a screenshot reference, and the plan to destroy everything at handover.
```

#### Task 2 — Write the operations runbook

`Task 2 · parent: Epic 4 › Story 4 · 23 Dec → 23 Dec · 2 h`

```text
Goal: Another engineer can operate the platform day to day.
Approach: deliverables/runbooks/: access (SSM session and port forwarding), start/stop, find the public IP, deploy and roll back, read dashboards and logs, answer each alert, rotate a secret, re-run the data job.
Done when: Every alert rule links to a runbook section, and the steps were followed once to check them.
```

#### Task 3 — Write the recovery plan and test report

`Task 3 · parent: Epic 4 › Story 4 · 24 Dec → 24 Dec · 2 h`

```text
Goal: The client knows how each failure is recovered, how long it takes and how much data could be lost.
Approach: Recovery plan per scenario (pod, database, queue, server, full rebuild, bad release) with steps, RTO and RPO; test report from the W4 drills and failure tests with measured times.
Done when: RECOVERY_PLAN.md and the test report are pushed with measured RTO/RPO.
```

#### Task 4 — Finish the technical specification, decision records and checkpoint 4 evidence

`Task 4 · parent: Epic 4 › Story 4 · 24 Dec → 24 Dec · 4 h`

```text
Goal: The documents describe what was actually built, and Checkpoint 4 can be checked from one page.
Approach: Update the Technical Specification to the final design and versions, close every Proposed ADR (Accepted or Superseded), update the architecture diagram, write the checkpoint 4 evidence page.
Done when: No Proposed ADR is left, the final Technical Specification matches PROD, and the evidence page is in Redmine.
```

---

## Epic 5 — W5 Freeze, present and hand over

`Epic 5 · 28 Dec → 30 Dec`

```text
Goal: Deliver a frozen, declared final release, present it live to the client, and leave nothing billable on AWS.
Approach: Fixes only after the feature freeze, final release tag and declaration, slides, rehearsal, presentation with live demo and live destroy, then clean-up and reflection.
Done when: v1.0.0 is tagged, the release declaration and slides are on Redmine by 29 Dec, the presentation is given, AWS is empty, and all tickets and time logs are closed. All Stories below are closed.
```

### Story 1 — The final release is declared

`Story 1 · parent: Epic 5 · 28 Dec → 29 Dec`

```text
Goal: The client knows exactly what is in PROD, how well it works, what it costs and what is still open.
Approach: Fix and tidy during the feature freeze, rehearse, then tag and declare at the final freeze.
Done when: v1.0.0 is tagged and the release declaration and slides are submitted on Redmine on 29 Dec.
```

#### Task 1 — Fix the remaining issues after the feature freeze

`Task 1 · parent: Epic 5 › Story 1 · 28 Dec → 28 Dec · 4 h`

```text
Goal: Everything shown at the checkpoints still works on the final day.
Approach: No new features. Re-check every must-have in PROD, fix open Bugs, remove unused files, update docs where they drifted.
Done when: No open Bug blocks the demo and every must-have check passes again.
```

#### Task 2 — Rehearse the live demo

`Task 2 · parent: Epic 5 › Story 1 · 28 Dec → 28 Dec · 3 h`

```text
Goal: The 20-minute presentation runs on time and survives a surprise.
Approach: Script the demo: app, a change going to PROD, health and an alert, one recovery, start the destroy. Prepare the commands (port forwards, kubectl, terraform) and a fallback for each step. Run it once with a timer.
Done when: A full rehearsal fits in 20 minutes and the demo script is saved.
```

#### Task 3 — Tag v1.0.0 and write the release declaration

`Task 3 · parent: Epic 5 › Story 1 · 29 Dec → 29 Dec · 3 h`

```text
Goal: Freeze what is delivered and state it honestly.
Approach: Tag v1.0.0 on main. Release declaration: image tags running in PROD per service, measured SLO, RTO/RPO, cost, known issues and limits (single node, self-signed certificate, mock payment).
Done when: The tag is pushed and the declaration is submitted on Redmine.
```

#### Task 4 — Prepare the slides (at most 8)

`Task 4 · parent: Epic 5 › Story 1 · 29 Dec → 29 Dec · 3 h`

```text
Goal: Tell the client the problem, what was built and why, and the results, in at most 8 slides.
Approach: Problem, architecture, delivery flow, observability and SLO, recovery results, data report, cost, lessons/known issues.
Done when: The slides are submitted on Redmine on 29 Dec.
```

### Story 2 — The platform is handed over and removed

`Story 2 · parent: Epic 5 · 30 Dec`

```text
Goal: The client sees the finished platform live, and the AWS account is left clean.
Approach: Present with a running platform, start terraform destroy live, then prove clean-up and close the project.
Done when: Presentation given, nothing billable left on AWS with proof on Redmine, reflection written, all tickets closed.
```

#### Task 1 — Present the platform and start the destroy live

`Task 1 · parent: Epic 5 › Story 2 · 30 Dec → 30 Dec · 2 h`

```text
Goal: Hand the platform over in the final meeting.
Approach: Platform running before the slot. Slides, live demo from the rehearsed script, questions, then start terraform destroy at the end.
Done when: The presentation is given and the destroy is running.
```

#### Task 2 — Prove nothing billable is left and close the project

`Task 2 · parent: Epic 5 › Story 2 · 30 Dec → 30 Dec · 3 h`

```text
Goal: No cost continues after the engagement, and the project record is complete.
Approach: Check EC2, EBS volumes and snapshots, S3 buckets, ECR, CloudWatch log groups, SSM parameters, SNS, schedules and Lambda with the Owner tag and in Cost Explorer; post the proof. Write the reflection (what went well, what I would change, the hardest problem I solved). Close tickets and complete time logs.
Done when: The clean-up proof and reflection are on Redmine, and every ticket is closed with time logged.
```

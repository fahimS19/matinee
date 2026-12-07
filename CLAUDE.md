# Matinee

Cinema booking app made production-ready for the BJIT Academy YSD6 DevOps final project (1–29 Dec 2026). The platform is the deliverable; the app stays minimal and mock-heavy.

## Read first
- `docs/ARCHITECTURE.md` — services, APIs, data model, environments, naming. Source of truth.
- `docs/adr/` — decision records, one file each (`0001-….md`; index in `docs/adr/README.md`). Don't contradict an Accepted ADR; propose a new one instead.
- `docs/BUILD_PLAN.md` — order of work, current status, open items.
- `services/<name>/README.md` — per-service details once the service exists.
- Client documents, in `docs/` under the Documentation Guideline names: `01-brd.md`, `02-wbs.md`, `03-project-plan.md`, `04-technical-specification.md` (diagram in `docs/diagrams/`), `redmine-plan.md` (every ticket with dates and descriptions); in W4 `06-runbook.md`, `07-recovery.md`, `08-cost-report.md`, `09-release-declaration.md`. Keep them in step with ARCHITECTURE.md.

## Hard rules
- Never `git commit`, `git push`, rewrite history or switch branches. The engineer commits.
- No secrets, keys, tokens or passwords in any file. Use env vars / Kubernetes Secrets; sample values only in `.env.example`.
- Until the first application-code commit exists, don't create Docker, Kubernetes, Terraform or pipeline files.
- Follow ARCHITECTURE.md §2.2 conventions in every service: port 8080, `/healthz`, `/readyz`, `/metrics`, JSON logs, `X-Request-ID`, env-only config, graceful SIGTERM, unit tests.
- Keep features minimal. No new endpoints, services or tools beyond ARCHITECTURE.md without asking.
- Pin versions (no `latest`). No Bitnami charts/images. Non-root, read-only containers.
- AWS names: `trainee-30246-matinee-<type>-<role>[-<nn>]`; 5 tags on every resource; IAM roles need boundary `BJIT-ACADEMY-YSD6-DEVOPS-CLOUD-TRAINEES-BOUNDARY`. Only `t3a.medium`, gp3 ≤ 30 GB, no NAT/EIP/LB.
- Code must be explainable line by line: prefer the standard library and plain code over clever abstractions; comment only non-obvious choices.
- Commit message format to suggest: `refs #<ticket> <summary>`: the Redmine reference first, then a short lowercase summary; no `<type>(<scope>):` prefix (ADR-045). Branch names: `<type>/RM-<ticket>-<short-desc>`, e.g. `feature/RM-659341-implement-booking-service` (ADR-039).

## After every change
1. Update the affected docs: ARCHITECTURE.md (contracts, env vars, layout), the service README, BUILD_PLAN.md (tick boxes, add a status-log row), a new or superseding record in `docs/adr/` if a decision was made or changed, and the client documents in `docs/` if what they describe changed.
2. Run the service's tests and linter and report the real result.
3. Suggest a commit message; don't commit.

## Stack
Go (user-svc, booking-svc) · Node.js 24 + TypeScript/Fastify (catalog-svc) · Python 3.14 FastAPI/pika (payment-svc, notification-svc) · React + Vite (frontend) · PostgreSQL · MongoDB · Redis · RabbitMQ · k3s · Argo CD + Argo Rollouts · Jenkins · Terraform · Vagrant/VirtualBox · AWS (EC2, S3, ECR, SSM, CloudWatch, SNS, EventBridge) · Databricks Free Edition.

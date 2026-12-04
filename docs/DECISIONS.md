# Matinee — Decision Records

Format (handbook §5.1): problem, options, decision, why, consequences. Status: `Accepted`, `Proposed` (needs a check or approval), `Superseded by ADR-nnn`. Add new records at the end; never delete one — supersede it.

| ADR | Title | Status |
|---|---|---|
| 001 | Write own application code | Accepted |
| 002 | Languages: Go, Node.js (TypeScript), Python | Accepted |
| 003 | REST/JSON between services, not gRPC | Accepted |
| 004 | RabbitMQ for background work | Accepted |
| 005 | One PostgreSQL server, one database and login per service | Accepted |
| 006 | MongoDB for the catalog | Accepted |
| 007 | Redis for seat holds | Accepted |
| 008 | RS256 JWT verified locally by each service | Accepted |
| 009 | Mock payment with idempotency key | Accepted |
| 010 | DEV on a Vagrant + VirtualBox VM, not WSL | Accepted |
| 011 | PROD on k3s on a single EC2 instance | Accepted |
| 012 | One bootstrap script for DEV and PROD | Accepted |
| 013 | Data stores as own StatefulSets with official images | Accepted |
| 014 | PROD network: one public subnet, no NAT, admin via SSM | Accepted |
| 015 | Jenkins for CI, inside the DEV VM | Accepted |
| 016 | GitOps with Argo CD; Jenkins writes image tags to Git | Accepted |
| 017 | Argo Rollouts canary with automatic rollback | Accepted |
| 018 | Kustomize for own apps, Helm for third-party components | Accepted |
| 019 | One registry (ECR), immutable tags, promote the same image | Accepted |
| 020 | Secrets: SSM + External Secrets (PROD), Sealed Secrets (DEV) | Accepted |
| 021 | Observability: Prometheus stack + Fluent Bit → CloudWatch | Accepted |
| 022 | Alerts by SNS email; CloudWatch watchdog for the server | Accepted |
| 023 | Backups: logical dumps to S3 + EBS snapshots | Accepted |
| 024 | Scheduled start/stop with EventBridge Scheduler | Accepted |
| 025 | Data flow: export job → S3 raw → Databricks (push) | Accepted |
| 026 | Data generator drives the public API | Accepted |
| 027 | TLS with a self-signed certificate on the Gateway | Accepted |
| 028 | Monorepo, trunk-based branching, Conventional Commits | Accepted |
| 029 | Terraform with S3 remote state and native locking | Accepted |
| 030 | Admin UIs private, reached by SSM port forwarding | Accepted |
| 031 | Per-workload AWS access on k3s | Proposed |
| 032 | AWS region: us-east-1 | Accepted |
| 033 | Two EBS volumes (root 20 GB + data 10 GB) | Proposed |
| 034 | Gateway: Traefik controller with the Kubernetes Gateway API | Accepted |
| 035 | Database schema created by the service at startup (embedded, idempotent SQL) | Accepted |
| 036 | Catalog seed inside catalog-svc, stable ids and upserts | Accepted |
| 037 | catalog-svc has no authentication | Accepted |
| 038 | Transactional outbox for `booking.confirmed` | Accepted |
| 039 | Branch names `<type>/RM-<ticket>-<desc>`; LF line endings for Go and shell files | Accepted |
| 040 | notification-svc: quorum queue with delivery limit, reject-based retry, in-memory dedupe | Accepted |
| 041 | Frontend keeps the login token in `sessionStorage` | Accepted |
| 042 | Python transitive dependencies locked with `constraints.txt` | Accepted |
| 043 | Container images and the local compose stack | Accepted |
| 044 | Grafana on the engineer's laptop; Prometheus and Alertmanager stay in each cluster | Accepted |
| 045 | Commit messages start with the Redmine reference: `refs #<ticket> <summary>` | Accepted |

---

## ADR-001 Write own application code
- **Problem:** Need a cinema booking app with ≥ 4 services, ≥ 2 data stores, sync + async communication, > 1 language — and every line must be explainable.
- **Options:** Open-source project; own code (AI-assisted); mix.
- **Decision:** Own code, minimal features.
- **Why:** Open-source cinema apps rarely match the required shape and are hard to explain line by line. Own code fixes languages, stores and contracts to the platform's needs. Features earn no marks.
- **Consequences:** Week 1 time goes into writing the app; scope must stay tiny (browse, hold, pay, ticket).

## ADR-002 Languages: Go, Node.js (TypeScript), Python
- **Problem:** Handbook requires more than one language.
- **Options:** Java/Spring; Go; Node.js; Python; .NET.
- **Decision:** Go for user-svc and booking-svc; Node.js 24 LTS + TypeScript (Fastify) for catalog-svc; Python 3.14 (FastAPI) for payment-svc and notification-svc; React for the frontend.
- **Why:** Small images and low memory (Go), familiar to the engineer (JS, Python), good client libraries for Postgres, MongoDB, Redis, RabbitMQ in all three. Java was rejected for memory on a 4 GiB node.
- **Consequences:** Three toolchains in CI (lint/test per language). Go is being learned during the project.

## ADR-003 REST/JSON between services, not gRPC
- **Problem:** booking-svc must call catalog-svc and payment-svc directly.
- **Options:** REST/JSON; gRPC.
- **Decision:** REST/JSON over HTTP.
- **Why:** No code generation across three languages, debuggable with `curl`, routable by Traefik, enough for the traffic.
- **Consequences:** No schema enforcement by the transport; contracts are documented in ARCHITECTURE.md §2.4 and covered by tests.

## ADR-004 RabbitMQ for background work
- **Problem:** Sending the e-ticket must not block or fail the booking.
- **Options:** Kafka; NATS JetStream; RabbitMQ; Redis Streams.
- **Decision:** RabbitMQ: topic exchange `matinee.events`, durable queue, persistent messages, publisher confirms, manual acks, dead-letter queue, memory watermark.
- **Why:** Widely used, well documented, right fit for task queues. Kafka needs ~1 GiB+ RAM for a few messages a minute. NATS is lighter but less familiar.
- **Consequences:** ~150–250 MiB RAM on PROD. Notification processing must be idempotent (by `eventId`).

## ADR-005 One PostgreSQL server, one database and login per service
- **Problem:** user, booking and payment need relational storage; each must own its data; RDS is not allowed and RAM is scarce.
- **Options:** One server per service; one server with separate databases and logins; shared schema.
- **Decision:** One PostgreSQL server; databases `users`, `bookings`, `payments`; logins `user_svc`, `booking_svc`, `payment_svc`, each limited to its own database; read-only `etl_reader` for the export.
- **Why:** Ownership is enforced by credentials while running one process instead of three.
- **Consequences:** The server is a shared failure point (documented). Splitting later is a config change.

## ADR-006 MongoDB for the catalog
- **Problem:** Second kind of data store required; catalog data is document-shaped (movies with genres, nested metadata).
- **Options:** Keep everything in PostgreSQL; MongoDB.
- **Decision:** MongoDB for movies, halls and shows.
- **Why:** Natural fit for flexible movie metadata; satisfies "at least two different ways of storing data".
- **Consequences:** Separate backup tool (`mongodump`); WiredTiger cache capped to save RAM.

## ADR-007 Redis for seat holds
- **Problem:** Two customers can pick the same seat while one is still paying.
- **Options:** Hold rows in PostgreSQL with expiry + cleanup job; Redis keys with TTL.
- **Decision:** Redis `SET seat:{showId}:{seatId} <holdId> NX EX 300`; `UNIQUE(show_id, seat_id)` in PostgreSQL as the final guard.
- **Why:** Atomic "only if free" and automatic expiry in one command, sub-millisecond, no cleanup code.
- **Consequences:** Holds are lost if Redis restarts (acceptable: customer re-selects). Redis is not backed up.

## ADR-008 RS256 JWT verified locally by each service
- **Problem:** Services must know who the caller is without calling user-svc on every request.
- **Options:** Session lookup in user-svc; HS256 shared secret; RS256 key pair.
- **Decision:** user-svc signs RS256 tokens (60 min); other services verify the signature with the public key.
- **Why:** No per-request dependency on user-svc; only user-svc can mint tokens; the public key is not secret.
- **Consequences:** No server-side logout before expiry. Key rotation = new key pair + redeploy.

## ADR-009 Mock payment with idempotency key
- **Problem:** Payments are required for the flow but integrations are out of scope (instructor guidance).
- **Options:** Real sandbox gateway; mock service.
- **Decision:** payment-svc approves every card except `4000000000000002`; `idempotency_key` (= booking ID) is UNIQUE; a repeated key returns the stored result. Only the last 4 digits are stored.
- **Why:** Gives a real service boundary, a failure path for demos, and safe retries, with no external dependency.
- **Consequences:** No real money flow; documented as a mock. Because only the last 4 digits are stored, a repeated key is compared on booking, user, amount, currency and last 4 digits: a different card with the same last 4 digits counts as the same request (returns the stored result, not `409`).

## ADR-010 DEV on a Vagrant + VirtualBox VM, not WSL
- **Problem:** Must-have 1 requires DEV on a virtual machine on the laptop; must-have 2 requires rebuild from code.
- **Options:** WSL2; Vagrant + VirtualBox; Vagrant + Hyper-V; Multipass.
- **Decision:** Vagrant + VirtualBox, Ubuntu 24.04, 4 vCPU, 10 GiB, private IP `192.168.56.10`.
- **Why:** Clearly a VM; `vagrant destroy -f && vagrant up` rebuilds it from the repo; fixed IP; resources defined in code; mirrors the PROD Ubuntu host. WSL has networking/systemd/iptables quirks PROD doesn't have.
- **Consequences:** Hyper-V is active (WSL2), so VirtualBox runs through it and is slower; verified on the first DEV day. Fallback: Vagrant Hyper-V provider.

## ADR-011 PROD on k3s on a single EC2 instance
- **Problem:** Kubernetes required in PROD; EKS, load balancers and more than one server are not allowed; 4 GiB RAM.
- **Options:** EKS (not allowed); kubeadm; MicroK8s; k3s.
- **Decision:** k3s single node on `t3a.medium`.
- **Why:** Certified Kubernetes with the lowest overhead; bundled Traefik, ServiceLB, local-path storage, metrics-server and NetworkPolicy enforcement.
- **Consequences:** Single point of failure (documented, mitigated by auto-recover and fast rebuild). Memory budget is tight (ARCHITECTURE.md §9).

## ADR-012 One bootstrap script for DEV and PROD
- **Problem:** DEV and PROD should be built the same way.
- **Options:** Separate scripts; Ansible; one shell script.
- **Decision:** `infra/bootstrap/install-k3s.sh` is run by the Vagrant provisioner and by EC2 user-data, with environment-specific variables.
- **Why:** Same k3s version and flags in both environments; one thing to explain and test.
- **Consequences:** The script must be idempotent and parameterised.

## ADR-013 Data stores as own StatefulSets with official images
- **Problem:** PostgreSQL, MongoDB, Redis and RabbitMQ must run in the cluster (no managed services allowed).
- **Options:** Bitnami Helm charts; operators (CloudNativePG, MongoDB operator); own manifests with official images.
- **Decision:** Own StatefulSet manifests using official images with pinned tags.
- **Why:** Fully explainable, lowest memory, no operator overhead, avoids Bitnami's image distribution changes.
- **Consequences:** Backups, init (databases, logins) and upgrades are scripted by us.

## ADR-014 PROD network: one public subnet, no NAT, admin via SSM
- **Problem:** No NAT gateway, load balancer or Elastic IP; customers must reach the app; nothing else should be public.
- **Options:** Private subnet + NAT instance; public subnet with tight security group.
- **Decision:** One public subnet; SG inbound 80/443 only; no SSH, no 6443; SSM Session Manager and port forwarding for admin; free S3 gateway endpoint; IMDSv2.
- **Why:** The instance needs internet egress and must serve customers; a NAT instance would add cost and a second server, which is not allowed.
- **Consequences:** Public IP changes on every start (published to SSM + SNS). Exposure is controlled by SG + NetworkPolicies.

## ADR-015 Jenkins for CI, inside the DEV VM
- **Problem:** Need a CI server; the engineer knows Jenkins; the PROD server can't host it (one server, 4 GiB).
- **Options:** GitHub Actions; Jenkins on the laptop; Jenkins on the PROD server.
- **Decision:** Jenkins in Docker (Compose) on the DEV VM, outside k3s, configured as code (JCasC), polling GitHub.
- **Why:** Known tool; a broken cluster doesn't break CI; no inbound webhooks to the laptop needed.
- **Consequences:** CI runs only when the laptop is on. Jenkins needs AWS credentials to push to ECR: the engineer's key in the Jenkins credential store, used only to assume `role-ci` (ECR push only).

## ADR-016 GitOps with Argo CD; Jenkins writes image tags to Git
- **Problem:** Deploy to DEV and PROD without exposing the PROD Kubernetes API and with full traceability.
- **Options:** Jenkins `kubectl apply`/`helm upgrade` (push); Argo CD or Flux (pull).
- **Decision:** Argo CD in each cluster (trimmed install) syncs `deploy/` from Git with auto-sync, self-heal and prune. Jenkins promotes by committing the new image tag to the env overlay.
- **Why:** PROD never needs inbound admin access; every deployment is a Git commit; rollback = `git revert`; manual drift is reverted. Argo CD's UI helps operation and demos. Flux was lighter but has no built-in UI.
- **Consequences:** Jenkins needs push access to the repo (deploy key / bot token). Pipelines ignore deploy-only commits.

## ADR-017 Argo Rollouts canary with automatic rollback
- **Problem:** A bad release must be rolled back without downtime.
- **Options:** Plain Deployment rolling update + manual rollback; Argo Rollouts; Flagger.
- **Decision:** Argo Rollouts canary 20 % → 50 % → 100 % with Prometheus analysis (error rate, p95 latency); abort on failure. Services behind the gateway (frontend, user-svc, catalog-svc, booking-svc) split traffic by changing the weights on their Gateway API `HTTPRoute` through the Argo Rollouts Gateway API plugin (ADR-034). Internal services (payment-svc, notification-svc) use a replica-based canary (no traffic router).
- **Why:** Automatic, metric-driven rollback; integrates with Argo CD; exact traffic percentages instead of pod-count approximations.
- **Consequences:** Business services use `Rollout` instead of `Deployment`, with a stable and a canary `Service` each; analysis templates must be maintained; Argo CD must ignore the `HTTPRoute` backend weights that Rollouts changes (`ignoreDifferences`), otherwise self-heal fights the canary.

## ADR-018 Kustomize for own apps, Helm for third-party components
- **Problem:** Need per-environment configuration and a simple way for Jenkins to change one image tag.
- **Options:** Helm everywhere; Kustomize everywhere; mix.
- **Decision:** Kustomize `base` + `overlays/{dev,prod}` per service; Jenkins uses `kustomize edit set image`. Third-party (Argo CD, Argo Rollouts, kube-prometheus-stack, External Secrets, Sealed Secrets, Fluent Bit) via Helm charts with values in the repo.
- **Why:** Plain YAML for our apps is easy to read and diff; Helm is how third-party tools are distributed.
- **Consequences:** Two templating styles to know.

## ADR-019 One registry (ECR), immutable tags, promote the same image
- **Problem:** PROD must run exactly the build that passed DEV.
- **Options:** Rebuild per environment; separate registries; one registry with immutable tags.
- **Decision:** All images in ECR with tag immutability and scan on push; tag = 7-char git SHA; DEV and PROD reference the same tag. DEV pulls with a short-lived ECR token refreshed by a Jenkins job.
- **Why:** Same tag in an immutable repo = same bytes; no rebuild drift.
- **Consequences:** DEV depends on ECR (internet) for pulls.

## ADR-020 Secrets: SSM + External Secrets (PROD), Sealed Secrets (DEV)
- **Problem:** No secrets in code or images; AWS guideline says Parameter Store for secrets.
- **Options:** Plain Kubernetes Secrets; SOPS; Sealed Secrets; External Secrets + SSM.
- **Decision:** PROD: SSM Parameter Store (SecureString) → External Secrets Operator using the instance role. DEV: Sealed Secrets (encrypted in Git).
- **Why:** PROD secrets live in AWS, outside Git, auditable; DEV has no AWS identity in-cluster, and Sealed Secrets works natively with Argo CD.
- **Consequences:** Two mechanisms; the secret names and keys are identical in both environments so apps don't notice.

## ADR-021 Observability: Prometheus stack + Fluent Bit → CloudWatch
- **Problem:** See every service's health, measure an SLO, keep logs — within ~700 MiB.
- **Options:** kube-prometheus-stack + Loki; Prometheus + CloudWatch Logs; CloudWatch only.
- **Decision:** kube-prometheus-stack trimmed (3-day retention), Grafana, Alertmanager; Fluent Bit → CloudWatch Logs (7 days) in PROD; SLO rules generated with Sloth CLI.
- **Why:** Prometheus is needed for canary analysis and SLOs; shipping logs off the node saves RAM and survives node loss; 7-day retention matches the AWS guideline.
- **Consequences:** Logs searched in CloudWatch, metrics in Grafana.
- **Note:** Where Grafana runs is replaced by ADR-044 (on the laptop, not in the clusters).

## ADR-022 Alerts by SNS email; CloudWatch watchdog for the server
- **Problem:** Alerts must reach a person; no paid third-party services; in-cluster alerting dies with the node.
- **Options:** Slack/Discord webhooks; SMTP; SNS.
- **Decision:** Alertmanager SNS receiver (instance role) → email. CloudWatch alarm on EC2 status checks with auto-recover → same topic. DEV → Mailpit.
- **Why:** SNS is an allowed AWS service; the CloudWatch alarm covers the "whole server down" case.
- **Consequences:** Email subscription must be confirmed once per rebuild.

## ADR-023 Backups: logical dumps to S3 + EBS snapshots
- **Problem:** Prove restore; state RPO/RTO; no managed database backups available.
- **Options:** Velero; logical dumps; volume snapshots.
- **Decision:** Daily `pg_dump` + `mongodump` to the backup bucket (14-day lifecycle) before shutdown, plus daily EBS snapshot of the data volume (keep 7, pruned by Lambda).
- **Why:** Logical dumps restore anywhere (including a rebuilt instance); snapshots give a fast whole-volume restore. Velero adds memory and complexity.
- **Consequences:** RPO up to 24 h; documented in the recovery plan.

## ADR-024 Scheduled start/stop with EventBridge Scheduler
- **Problem:** Server must stop every evening and start every working day, automatically.
- **Options:** Lambda + EventBridge rule; EventBridge Scheduler universal targets.
- **Decision:** EventBridge Scheduler: start 09:00, stop 19:00 Asia/Dhaka, Mon–Fri, via `role-scheduler`.
- **Why:** No code to maintain; time zone support built in.
- **Consequences:** Public IP changes each start (ADR-014); scheduled jobs (backup, export) run before 19:00.

## ADR-025 Data flow: export job → S3 raw → Databricks (push)
- **Problem:** Must-have 8 with Databricks Free Edition, which can't pull from S3.
- **Options:** In-cluster ETL; Databricks pulling S3 (not possible); push from the platform.
- **Decision:** `data-export` CronJob at 17:30: incremental bookings (by `updated_at`) + shows with capacity → CSV in `s3://…-s3-data-raw/<entity>/date=YYYY-MM-DD/` → Databricks volume → `run-now` with the date. Bronze → silver (MERGE, checks) → gold → AI/BI dashboard. Asset Bundle as code. Runs from PROD; DEV writes to MinIO only.
- **Why:** Follows the data guideline; raw kept immutably; date parameter enables safe re-runs and backfills.
- **Consequences:** Depends on Free Edition quotas; path tested in week 1.

## ADR-026 Data generator drives the public API
- **Problem:** No real customers; reports need daily data.
- **Options:** Insert rows directly into databases; call the public API.
- **Decision:** `data-generator` CronJob registers users and makes holds and bookings through the gateway during working hours.
- **Why:** Realistic data and continuous end-to-end traffic that also exercises metrics, SLOs and the queue.
- **Consequences:** Generator traffic must be distinguishable in metrics (user agent `matinee-data-generator`).

## ADR-027 TLS with a self-signed certificate on the Gateway
- **Problem:** No domain or certificate budget; public IP changes daily.
- **Options:** Plain HTTP; cert-manager self-signed issuer; Traefik default certificate; self-signed certificate created at bootstrap; free DNS-based certificates (third-party, not allowed).
- **Decision:** PROD: the Gateway's HTTPS listener references a self-signed certificate Secret `matinee-tls` (namespace `platform`) that `install-k3s.sh` generates with `openssl` on the node; HTTP → HTTPS redirect at Traefik's `web` entrypoint. DEV: plain HTTP. Traefik's built-in default certificate is not usable because a Gateway API HTTPS listener must reference a certificate.
- **Why:** Encrypts traffic with zero extra components; the private key never exists in Git.
- **Consequences:** Browser warning; documented as a known issue. A rebuild generates a new certificate.

## ADR-028 Monorepo, trunk-based branching, Conventional Commits
- **Problem:** Handbook requires one private repository and traceability to Redmine.
- **Options:** Repo per service (not allowed); monorepo with GitFlow; monorepo trunk-based.
- **Decision:** Monorepo; short-lived branches `<type>/<ticket>-<desc>` merged to `main` via PR; commits `<type>(<scope>): <summary> refs #<ticket>`; no force push or history rewrite; release tags `vX.Y.Z`.
- **Why:** Simple for one engineer; every change traceable to a ticket; matches the per-service CI filter.
- **Consequences:** Path-based change detection in Jenkins.
- **Amended by ADR-039:** branch names are `<type>/RM-<ticket>-<desc>`.
- **Amended by ADR-045:** commit messages are `refs #<ticket> <summary>`; the rest of this record stands.

## ADR-029 Terraform with S3 remote state and native locking
- **Problem:** PROD infrastructure as code, rebuildable by someone else.
- **Options:** CloudFormation; Terraform local state; Terraform S3 state.
- **Decision:** Terraform; `state-bootstrap` stack creates `trainee-30246-matinee-s3-iac-state` (versioned, encrypted); `prod` stack uses the S3 backend with `use_lockfile = true`; provider `default_tags` sets the 5 tags.
- **Why:** Industry standard; state survives laptop loss; native S3 locking needs no DynamoDB.
- **Consequences:** State bucket is created by a tiny stack with local state first.

## ADR-030 Admin UIs private, reached by SSM port forwarding
- **Problem:** Argo CD, Grafana and Prometheus must not be public in PROD.
- **Options:** Public with login; IP allow-list; SSM port forwarding.
- **Decision:** No ingress for admin UIs in PROD; access via `aws ssm start-session` port forwarding to the node.
- **Why:** Nothing public that doesn't need to be; no extra ports.
- **Consequences:** Demo needs a prepared port-forward command (in the runbook).

## ADR-031 Per-workload AWS access on k3s — Proposed
- **Problem:** k3s has no IRSA/Pod Identity; the data guideline wants the export job to have its own role.
- **Options:** Instance role for everything; instance role + `sts:AssumeRole` into `role-export` for the export job; self-hosted IRSA (OIDC discovery in S3).
- **Decision (proposed):** Minimal instance role; export job assumes `role-export` (S3 data-raw write + Databricks token read only). Self-hosted IRSA is a stretch goal.
- **Why:** Keeps least privilege without extra components.
- **Consequences:** Any pod that can reach IMDS could assume the role; mitigated by NetworkPolicy egress rules. Verify the boundary allows `sts:AssumeRole` between own roles.

## ADR-032 AWS region: us-east-1
- **Problem:** One region for everything.
- **Options:** us-east-1 (N. Virginia); ap-southeast-1 (Singapore, lowest latency from Bangladesh); ap-south-1 (Mumbai).
- **Decision:** `us-east-1`, the region my AWS CLI is configured for.
- **Why:** Cheapest region (t3a.medium, EBS, IPv4) and every allowed service is available there. Latency from Bangladesh (~250 ms) is acceptable for a demo platform with no real customers.
- **Consequences:** Set once as the Terraform variable `region`; the CLI profile, Databricks and every document use the same region. S3 bucket names are global, so they must still be free.

## ADR-033 Two EBS volumes (root 20 GB + data 10 GB) — Proposed
- **Problem:** Data should survive OS rebuilds and be snapshot separately; limit is gp3 up to 30 GB.
- **Options:** One 30 GB root; root 20 GB + data 10 GB.
- **Decision (proposed):** Two volumes, if the guideline's 30 GB is a total and a second volume is permitted.
- **Consequences:** Confirm with the trainer; fall back to one 30 GB root volume and logical backups only.

## ADR-034 Gateway: Traefik controller with the Kubernetes Gateway API
- **Problem:** The handbook wants one gateway in front of every service. Kubernetes has two ways to write routing rules: the Ingress API (frozen, no new features; the popular ingress-nginx controller is retired) and the Gateway API (its official successor). The canary (ADR-017) needs exact traffic weights.
- **Options:** Traefik + Ingress; Traefik + Traefik `IngressRoute` CRDs (vendor-specific); Traefik + Gateway API; install another controller (NGINX Gateway Fabric, Envoy Gateway, Istio).
- **Decision:** Keep the Traefik bundled with k3s as the controller and write all routing with the Gateway API (standard channel, `gateway.networking.k8s.io/v1`):
  - Traefik's Gateway API provider is enabled through a k3s `HelmChartConfig` written by `install-k3s.sh`; the chart's own default Gateway is disabled; GatewayClass `traefik`.
  - One `Gateway` `matinee-gateway` in namespace `platform`, kept in Git. DEV: HTTP listener only. PROD: HTTP + HTTPS listeners (ADR-027). Routes are accepted only from namespaces labelled `matinee.io/gateway-access: "true"`.
  - One `HTTPRoute` per exposed service, stored with the service (`deploy/apps/<service>/base/httproute.yaml`): `/` → frontend, `/api/users` → user-svc, `/api/catalog` → catalog-svc, `/api/booking` → booking-svc. `PathPrefix` matches, no path rewriting (ARCHITECTURE.md §2.2).
  - DEV admin UIs (Argo CD, Prometheus, Mailpit) get host-based `HTTPRoute`s; PROD admin UIs get none (ADR-030). Grafana runs on the laptop (ADR-044).
  - Argo Rollouts uses the `argoproj-labs/gatewayAPI` traffic-router plugin (pinned version and checksum) to set the canary weights on the `HTTPRoute`.
  - Local `docker compose`: no Kubernetes, so the gateway is a Traefik container (same version) with file-provider routes that mirror the `HTTPRoute`s.
- **Why:** Gateway API is the Kubernetes standard going forward and portable across controllers; weighted `backendRefs` give the canary exact percentages; no extra controller to install or feed with RAM, since Traefik already ships with k3s.
- **Consequences:**
  - Gateway listener ports must match Traefik's entrypoint ports (`8000` for `web`, `8443` for `websecure`); ServiceLB exposes them on the node as 80/443.
  - The Gateway API CRDs must be present (check whether the k3s Traefik CRD chart already includes them; otherwise install the pinned standard-channel CRDs from the bootstrap script).
  - Argo CD `ignoreDifferences` on `HTTPRoute` backend weights (ADR-017).
  - The Argo Rollouts controller needs RBAC to update `HTTPRoute`s, and downloads the plugin binary on start, so the version and checksum are pinned in its config.
  - Fewer copy-paste examples online than for Ingress; versions recorded in the Technical Specification.

## ADR-035 Database schema created by the service at startup (embedded, idempotent SQL)
- **Problem:** user-svc, booking-svc and payment-svc need their tables to exist in DEV, PROD, `docker compose` and after a full rebuild, with no manual step.
- **Options:** A migration tool (golang-migrate, Flyway, Alembic) run as a Job or init container; tables created by the platform's PostgreSQL init script; each service runs its own embedded SQL at startup.
- **Decision:** Each service embeds one `schema.sql` written to be idempotent (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`) and runs it at startup, retrying every 2 s for up to 30 s, then exits. The platform (PostgreSQL init) creates only the databases and logins (ADR-005); services never do. Logins therefore need `CREATE` on their own database's `public` schema.
- **Why:** No extra tool, image or Job; the schema ships with the code that uses it, so the same image works everywhere; the table definition is readable in one file.
- **Consequences:** No version table and no down-migrations. Later changes must stay additive and idempotent (`ALTER TABLE … ADD COLUMN IF NOT EXISTS`); a destructive change would need a new ADR (e.g. adopt a migration tool). With several replicas starting together, the statements are idempotent, so concurrent runs are safe.

## ADR-036 Catalog seed inside catalog-svc, stable ids and upserts
- **Problem:** There is no admin UI, so movies, halls and shows must be loaded by a script, in every environment and every day (shows are dated). ARCHITECTURE.md §11 had a separate `tools/seed/` folder.
- **Options:** Separate `tools/seed` program and image; `mongoimport` of JSON files; a `seed` command inside catalog-svc.
- **Decision:** `npm run seed` in catalog-svc (`src/seed.ts`, data in `src/seed-data.ts`), shipped in the same image, so it can run as a Kubernetes Job later. Ids are stable strings derived from the data (`mv-001`, `hall-1`, `sh-2026-12-03-h1-1830`); each show's movie and price depend only on its own date. Every document is upserted by `_id` (`replaceOne … upsert`); nothing is deleted. It loads today and the next 7 days in Asia/Dhaka.
- **Why:** One image and one set of types for the service and its data; no extra image to build and scan. Stable ids plus upserts make the seed safe to re-run any day: it never duplicates and only adds new days.
- **Consequences:** Seed data changes need a catalog-svc release. Old shows stay in the database (small: 11 shows a day). Something must run the seed daily so future days exist (CronJob, decided with the Kubernetes manifests).

## ADR-037 catalog-svc has no authentication
- **Problem:** ARCHITECTURE.md §2.2 listed `JWT_PUBLIC_KEY_FILE` for catalog-svc, but §2.3 makes listing movies and shows public, and catalog-svc has no other routes.
- **Options:** Load the key anyway for future protected routes; no JWT code in catalog-svc.
- **Decision:** catalog-svc has only public, read-only routes and no JWT verification or key. ADR-008 applies to services with protected routes (booking-svc; user-svc for `/me`).
- **Why:** Code that is never used is still code to explain, configure and mount; a missing key would otherwise be a startup failure for no benefit.
- **Consequences:** If catalog-svc ever gets a write or private route, it adds verification as in ADR-008 and takes the key again. Its NetworkPolicy and gateway route stay the same.

## ADR-038 Transactional outbox for `booking.confirmed`
- **Problem:** When a booking is confirmed, booking-svc must change PostgreSQL (status `CONFIRMED`) and send a message to RabbitMQ. These are two systems with no shared transaction. Publishing after the commit loses the event if the process dies in between, or if RabbitMQ is down. Publishing before the commit can announce a booking that then rolls back. RabbitMQ being down must also not stop bookings (ADR-004).
- **Options:** Publish right after the commit and accept the rare loss; publish inside the request and fail the booking when RabbitMQ is down; transactional outbox; change data capture (Debezium) from the PostgreSQL log.
- **Decision:** Transactional outbox in booking-svc.
  - The confirm transaction also inserts the event into table `outbox(id = eventId, routing_key, payload json, created_at, published_at)`.
  - A background loop in the same process reads unpublished rows every second (oldest first, at most 50) and publishes each to `matinee.events` (persistent, publisher confirms). It sets `published_at` only after the confirm.
  - On failure it reconnects with backoff (1 s doubling to 30 s).
  - booking-svc declares only the exchange (durable topic), when the loop first connects.
  - The `booking_outbox_pending` gauge shows rows waiting. `/readyz` does not check RabbitMQ.
- **Why:** The booking and its event are saved atomically, so no event is lost and none is invented. Bookings keep working while RabbitMQ is down, and events go out when it returns. It is one table and ~100 lines of plain Go. CDC needs Kafka Connect/Debezium, far beyond the memory budget.
- **Consequences:**
  - Delivery is at-least-once: a crash between the confirm and `published_at` re-sends the event, so notification-svc must deduplicate by `eventId` (already required by ADR-004).
  - Events are delayed by up to about a second, longer during an outage.
  - With two replicas, both relays may read the same row at the same moment and send it twice. This is also covered by deduplication, so no row locking (`FOR UPDATE SKIP LOCKED`) is added.
  - Published rows stay in the table (small; a cleanup can be added later).
  - The exchange drops a message no queue is bound to, so the queue must exist (declared by notification-svc) before events matter.

## ADR-039 Branch names `<type>/RM-<ticket>-<desc>`; LF line endings for Go and shell files
- **Problem:**
  - ADR-028 says branches are `<type>/<ticket>-<desc>` (e.g. `feat/1234-…`), but the engineer's branches are `feature/RM-<ticket>-<desc>`. The `RM-` prefix makes the Redmine ticket obvious in GitHub and Jenkins.
  - Separately, with `core.autocrlf=true` on Windows and no `.gitattributes`, Go files are checked out with CRLF. `gofmt -l` then lists every file as unformatted, although the committed files are fine.
- **Options:** Keep ADR-028's pattern and rename branches, or adopt the pattern in use. For line endings: ask every machine to set `core.autocrlf=false`, or commit a `.gitattributes`.
- **Decision:**
  - Branches are `<type>/RM-<ticket>-<short-desc>`, with type `feature`, `fix`, `infra`, `ci`, `deploy`, `docs`, `data` or `chore` (example `feature/RM-659341-implement-booking-service`).
  - Commit messages stay as in ADR-028 (replaced later by ADR-045: `refs #<ticket> <summary>`).
  - A root `.gitattributes` sets `* text=auto` and forces LF in the working tree for `*.go`, `go.mod`, `go.sum` and `*.sh`.
- **Why:** The rule should describe what is actually done. `.gitattributes` lives in the repo, so the line-ending rule holds on every clone and in Jenkins without per-machine git settings. Shell scripts with CRLF would also fail on the Linux VM and EC2.
- **Consequences:**
  - Any Jenkins branch filter must match `*/RM-*`.
  - Existing Go checkouts need their files rewritten with LF once (`gofmt -w .` in each Go service); the content does not change.

## ADR-040 notification-svc: quorum queue with delivery limit, reject-based retry, in-memory dedupe
- **Problem:** ADR-004 asks for manual acks, a DLQ on repeated failure and idempotency by `eventId`. Three details were open: how to count failed attempts, how to retry, and where to remember handled ids, with no database for notification-svc (§2.1, stateless).
- **Options:**
  - Counting: a classic queue plus a retry counter in a message header (re-publish on each failure); a quorum queue with `x-delivery-limit`.
  - Retry answer: `basic.nack` with requeue; `basic.reject` with requeue.
  - Dedupe store: Redis or a table; an in-memory set.
- **Decision:**
  - `notification.booking-confirmed` is a **quorum** queue with `x-dead-letter-exchange: matinee.dlx` and `x-delivery-limit: 5`; DLX `matinee.dlx` (durable topic) → `notification.booking-confirmed.dlq`. notification-svc declares all of it at every (re)connect.
  - Invalid message → `basic.reject` without requeue (DLQ at once). Send failure → wait 2 s, `basic.reject` **with requeue**; after 6 attempts RabbitMQ dead-letters it (reason `delivery_limit`).
  - Dedupe: the last 10 000 handled `eventId`s in memory, added only after a successful send.
- **Why:**
  - RabbitMQ counts deliveries itself, so no re-publish code and no header bookkeeping. Quorum queues are RabbitMQ's recommended durable queue type.
  - Since RabbitMQ 4.3, `basic.nack` with requeue no longer counts towards the delivery limit (only `basic.reject`, `modified` with `delivery-failed` and connection loss do). With `nack` a message that can never be sent would loop forever; the integration test caught this and now proves 6 attempts.
  - A restart is rare, and a lost dedupe set means at most one extra email, which at-least-once delivery (ADR-038) already allows. No new data store for the worker.
- **Consequences:**
  - A hand-made classic queue with the same name makes the declaration fail (`PRECONDITION_FAILED`) until it is deleted. The booking-svc README no longer recommends binding by hand.
  - Messages in the DLQ stay there until someone moves or re-publishes them; the "DLQ not empty" alert (§5) covers this.
  - The queue only exists after notification-svc first connects; events published before that are dropped by the exchange. Fixed in Phase 2 by a RabbitMQ definitions file loaded at broker start.
  - **Amended by ADR-043:** fixed earlier, with the compose stack. The definitions file is imported through the management API by a one-shot step before booking-svc starts, not with `load_definitions`.
  - A quorum queue uses a bit more memory and disk than a classic one; negligible at a few messages a minute.

## ADR-041 Frontend keeps the login token in `sessionStorage`
- **Problem:** user-svc returns the JWT in the login response body (§2.4). The browser must keep it somewhere to send `Authorization: Bearer …` to booking-svc and `/me`.
- **Options:** In memory only (lost on every reload); `localStorage` (survives closing the browser, shared by all tabs); `sessionStorage` (survives reloads, gone when the tab closes); an `httpOnly` cookie set by user-svc.
- **Decision:** `sessionStorage`, key `matinee.session` = `{token, expiresAt}`. The app logs out by itself at `expiresAt` (timer), never loads an expired token, and drops the token on any `401` to a call that sent it. The hold being paid for is kept in `sessionStorage` too, so `#/checkout` survives a reload.
- **Why:** A reload keeps the user logged in, but closing the tab ends the session, which suits shared demo machines. No backend change: the contract stays "token in the body, Bearer header".
- **Consequences:**
  - Any script on the page can read `sessionStorage`, so an XSS bug could steal a token (valid up to 60 min). Accepted for this demo; React escapes rendered text and there is no third-party script.
  - The real fix is an `httpOnly`, `Secure`, `SameSite=Strict` cookie set by user-svc, which scripts can't read. It needs a cookie-based login, booking-svc reading the cookie, and CSRF protection: a new ADR if it is ever done.
  - Each tab logs in separately.

## ADR-042 Python transitive dependencies locked with `constraints.txt`
- **Problem:** `pyproject.toml` pins only the direct dependencies of payment-svc and notification-svc. Their own dependencies (pydantic, starlette, anyio, …) float, so two image builds on different days could contain different code (BUILD_PLAN open item, due with the Dockerfiles).
- **Options:** Leave them unlocked; a `constraints.txt` from `pip freeze`; a hash-checked lock file from pip-tools or uv.
- **Decision:** Each Python service with dependencies commits a `constraints.txt` with every runtime package at an exact version. It is produced by `pip freeze` in a clean Linux `python:3.14.10-slim-trixie` container after `pip install .` (the command is in the file's header). The Dockerfile installs with `pip install -c constraints.txt .`. data-generator has no dependencies, so it has no file.
- **Why:** Plain pip, no extra tool to install or explain. Freezing inside the same Linux image as the runtime gives the Linux package set (a Windows freeze can differ, e.g. `colorama`). `pyproject.toml` stays the place where direct dependencies are chosen.
- **Consequences:**
  - No hashes: integrity relies on PyPI over HTTPS plus the Trivy scan. pip-tools/uv with `--require-hashes` is the upgrade path if that is ever needed.
  - Changing a dependency means regenerating the file in the same commit; a stale file fails the build with a version conflict, which is visible.
  - The developer `.venv` (`pip install -e ".[dev]"`) is not constrained; CI uses the image build.

## ADR-043 Container images and the local compose stack
- **Problem:** Every component needs an image (§2.2: multi-stage, non-root, read-only root FS, pinned), and the whole app must run locally as it will in Kubernetes: one gateway, one PostgreSQL with a login per service, the RabbitMQ topology present before the first event, and no secret in a file. Some details were open:
  - how Docker checks a distroless Go image that has no shell or curl;
  - how the RabbitMQ topology is created without putting a password in the definitions file;
  - which MongoDB login catalog-svc uses;
  - where the files that Phase 2 will reuse live.
- **Options:**
  - Go health: no Docker healthcheck; the `distroless :debug` variant (has busybox); a `healthcheck` subcommand in the binary.
  - Topology: `load_definitions` at boot; definitions with a user and a password hash; a one-shot import through the management API.
  - Mongo login: the root user; a dedicated login.
- **Decision:**
  - Go: `user-svc healthcheck` / `booking-svc healthcheck` makes a GET to `127.0.0.1:$PORT/readyz` (2 s timeout) and exits 0 or 1 (`healthcheck.go`, unit-tested). It is the image's `HEALTHCHECK`. The distroless base is pinned by digest because its `:nonroot` tag moves.
  - RabbitMQ: `deploy/platform/rabbitmq/definitions.json` (no users) is imported by `import-definitions.sh`, a POST to `/api/definitions` from a one-shot container, after the broker is healthy. booking-svc and notification-svc wait for it to complete. The login comes from `RABBITMQ_DEFAULT_USER`/`PASS` (env, `.env` locally, a Secret later). The broker runs as the image's `rabbitmq` user.
  - MongoDB: login `catalog_svc` with `readWrite` on `catalog`, created by `deploy/platform/mongo/init-catalog-user.js`; root is used by the init only.
  - PostgreSQL: `deploy/platform/postgres/init-databases.sh` creates the three databases owned by their logins, revokes `CONNECT` from `PUBLIC`, and gives `etl_reader` `SELECT` through default privileges.
  - Gateway: a Traefik container (`traefik:v3.8.0`, to match k3s's bundled version in Phase 2) with file-provider routes in `deploy/compose/traefik-routes.yml` mirroring the HTTPRoutes (ADR-034). Only `127.0.0.1:8000` (gateway), `8025` (Mailpit UI) and `15672` (RabbitMQ UI) are published.
  - Secrets: passwords only in the git-ignored `.env` (`.env.example` committed), JWT keys in git-ignored `keys/` as compose secrets (read-only, private key only in user-svc); `scripts/new-local-secrets.ps1` creates both.
  - Our containers: `read_only`, `no-new-privileges`, `cap_drop: ALL`; tmpfs only where needed (frontend `/tmp`). The catalog seed is a one-shot container of the catalog-svc image; the data-generator is under compose profile `tools`.
- **Why:**
  - The subcommand is 30 lines of standard library, keeps the runtime image free of a shell, and gives Docker a real readiness signal, so `depends_on: service_healthy` works.
  - `load_definitions` was tried first: RabbitMQ 4.4 then logs "Will not seed default virtual host and user: have definitions to load", so no login existed. A password hash in the file would be a secret in Git. The API import keeps the file secret-free and is idempotent.
  - A dedicated Mongo login enforces "data owned per service" as ADR-005 does for PostgreSQL.
  - Files under `deploy/platform/` are reused unchanged by the Phase 2 StatefulSets (ConfigMaps, a Job or init container for the import).
- **Consequences:**
  - The topology exists only once the import has run; in Kubernetes the import must also run before booking-svc (Job + readiness ordering or an init container).
  - Init scripts run only on an empty volume: changing a password in `.env` later needs `docker compose down -v` locally (data lost) or an `ALTER ROLE` by hand.
  - Running the healthcheck as root through `docker exec` created `.erlang.cookie` as root on a fresh volume and crashed the broker once, hence `user: rabbitmq`.
  - On Linux hosts the private key file (mode 600) must be made readable for uid 65532 (`chmod 644`, local dev key only).

## ADR-044 Grafana on the engineer's laptop; Prometheus and Alertmanager stay in each cluster
- **Problem:** The PROD server has ~3.6 GiB usable and the monitoring stack was the biggest single item (~700 MiB). I also want one place to look at DEV and PROD side by side.
- **Options:** Everything in each cluster (ADR-021 as written); everything on the laptop (WSL), scraping both clusters; split: Prometheus + Alertmanager in each cluster, Grafana on the laptop.
- **Decision:** Split. Prometheus (3-day retention) and Alertmanager stay in each cluster. Grafana runs as a Docker container on the laptop (WSL), with its datasources and dashboards provisioned from files in the repo. It reads DEV Prometheus over the VM's private network (host-based `HTTPRoute` `prometheus.matinee.local`) and PROD Prometheus through an SSM port forward.
- **Why:**
  - Argo Rollouts' canary analysis queries Prometheus from inside the cluster; the EC2 server cannot reach the laptop, so Prometheus must stay in PROD.
  - Alerts must fire when the laptop is off or asleep, so Alertmanager stays in PROD (→ SNS e-mail).
  - Grafana is only a viewer: it can live anywhere, and taking it off PROD saves ~150 MiB.
  - All on the laptop would also need an SSM tunnel open all the time to scrape PROD, and the PROD history would have gaps whenever the laptop sleeps.
- **Consequences:**
  - Dashboards are only visible while the laptop runs Grafana; PROD data is still collected and alerts still fire without it.
  - PROD Prometheus stays private (ADR-030): no new public port; the SSM port forward is the same one used for Argo CD.
  - DEV and PROD dashboards are the same files, with a datasource per environment.

## ADR-045 Commit messages start with the Redmine reference: `refs #<ticket> <summary>`
- **Problem:** ADR-028 put the reference at the end (`<type>(<scope>): <summary> refs #<ticket>`). The engineer's commits already start with `refs #<ticket>`, and the reviewer reads the ticket first.
- **Options:** Keep Conventional Commits with the reference at the end; reference first and keep `<type>(<scope>):`; reference first with a plain summary.
- **Decision:** `refs #<ticket> <summary>`: the Redmine reference first, then a short lowercase summary in the imperative (`refs #659866 add technical specification v1 and architecture diagram v1`). No `<type>(<scope>):` prefix; the type is already in the branch name (ADR-039).
- **Why:** The ticket is the first thing seen in `git log --oneline`, GitHub and Redmine's repository view; one rule, written the way it is actually done.
- **Consequences:** Jenkins' own commits follow the same pattern (`refs #<ticket> deploy <service> <sha> to dev`). Older commits keep their old messages (no history rewrite).


# Matinee — Technical Specification v1.1

Version 1.1, Checkpoint 2 corrections (Fri 11 Dec 2026). Version 1.0 was the Checkpoint 1 design (Fri 4 Dec 2026).

**Changes since 1.0** (what Week 2 changed, each with its decision record):
- DEV VM has 7 GiB instead of 6 GiB, so Jenkins, Argo CD and the app fit together (ADR-046).
- The academy role boundary changed three plans (ADR-049): Jenkins uses an IAM user `-user-ci` instead of `role-ci`; the public IP is not written to SSM (no `ssm:PutParameter`); no EBS snapshots from a role.
- PROD runs GitOps from its first boot: user-data installs k3s, the kubelet ECR credential provider (no pull Secret) and Argo CD; Argo CD installs External Secrets, which reads the app secrets from Parameter Store (ADR-053).
- The PROD server uses CPU credits `unlimited`, because `standard` stalled the first boot at the 20 % baseline (ADR-054, reviewed 11 Dec).
- k3s's own Gateway API CRD chart is skipped; `install-k3s.sh` installs the CRDs (ADR-055). Before this, the k3s chart retried forever and used ~1.4 CPU.
- The instance profile is named `trainee-30246-matinee-profile-ec2` (was the role's name).
- The start/stop schedule is in place from 11 Dec instead of Week 3 (ADR-056).
- Measured PROD memory and the rebuild times are in §14 and §5.

This is the **initial target design** of the DEV and PROD platforms. It will change as the work shows what works; the final version is delivered at Checkpoint 4. Full details (API contracts, data model, env vars) are in [ARCHITECTURE.md](ARCHITECTURE.md); the reasons for each choice are in [the decision records](adr/README.md) (ADR numbers below).

Trainee ID `30246` → every AWS name starts with `trainee-30246-matinee-`. AWS region: `us-east-1` (ADR-032).

---

## 1. Overview

![Matinee platform architecture v1](diagrams/architecture-v1.png)

*Architecture diagram v1. The editable source is `diagrams/architecture-v1.drawio` (open it at app.diagrams.net). The text diagram below is the same overview in short.*

```mermaid
flowchart LR
    dev([Engineer]) -->|git push| gh[(GitHub repo)]
    subgraph laptop["Laptop"]
      subgraph vm["DEV VM (Vagrant + VirtualBox)"]
        jenkins[Jenkins]
        devk3s[k3s DEV<br/>Argo CD · app · data stores · monitoring]
      end
    end
    gh -->|poll| jenkins
    jenkins -->|images| ecr[(AWS ECR)]
    jenkins -->|image tag commits| gh
    gh -->|Argo CD pulls| devk3s
    subgraph aws["AWS us-east-1"]
      ecr
      prodk3s[EC2 t3a.medium<br/>k3s PROD<br/>Argo CD · app · data stores · monitoring]
    end
    gh -->|Argo CD pulls| prodk3s
    ecr --> devk3s
    ecr --> prodk3s
    customers([Customers]) -->|HTTPS| prodk3s
    prodk3s -->|daily file| dbx[(Databricks Free Edition)]
```

Two Kubernetes clusters built the same way (one bootstrap script), one CI server, one registry, one Git repository as the single source of truth for what runs where.

## 2. Application (what the platform runs)

| Component | Job | Language | Data | Public route |
|---|---|---|---|---|
| frontend | Customer web UI | React + Vite on nginx | — | `/` |
| user-svc | Register, login, RS256 JWT | Go | PostgreSQL `users` | `/api/users` |
| catalog-svc | Movies, halls, shows | Node.js 24 + TypeScript | MongoDB `catalog` | `/api/catalog` |
| booking-svc | Seat map, holds, bookings | Go | PostgreSQL `bookings` + Redis | `/api/booking` |
| payment-svc | Mock payment, idempotent | Python 3.14 (FastAPI) | PostgreSQL `payments` | internal only |
| notification-svc | E-ticket on `booking.confirmed` (background) | Python 3.14 (pika) | — | none (consumer) |
| data-generator | Daily realistic bookings via the public API | Python | — | CronJob |
| data-export | Daily export to S3 and Databricks | Python | reads `bookings` | CronJob |

- Services call each other with REST/JSON (booking → catalog, booking → payment). booking-svc publishes `booking.confirmed` to RabbitMQ through a transactional outbox; notification-svc consumes it (ADR-003, 004, 038).
- One PostgreSQL server with one database and login per service; MongoDB for the catalog; Redis for 5-minute seat holds (ADR-005–007).
- Every container: port 8080, `/healthz`, `/readyz`, `/metrics`, JSON logs, config from env, non-root, read-only root filesystem, pinned base image.

## 3. Environments

| | DEV | PROD |
|---|---|---|
| Host | Vagrant VM, VirtualBox, Ubuntu 24.04, 4 vCPU, 7 GiB, IP `192.168.56.10` | EC2 `t3a.medium` (2 vCPU, 4 GiB), Ubuntu 24.04, public subnet |
| Built by | `infra/dev-vm/Vagrantfile` → `infra/bootstrap/install-k3s.sh` | Terraform (`infra/terraform/prod`) → user-data → same `install-k3s.sh` |
| Kubernetes | k3s, single node | k3s, single node |
| Deployments | Argo CD → `deploy/argocd/dev` | Argo CD → `deploy/argocd/prod` |
| CI | Jenkins in Docker on the VM (outside k3s) | none on the server |
| Images | ECR (pull token refreshed by a Jenkins job) | ECR (instance role + kubelet `ecr-credential-provider` v1.37.1, no pull Secret) |
| Secrets | Sealed Secrets | SSM Parameter Store + External Secrets Operator |
| Object storage | none (the export writes into its pod, ADR-065) | S3 |
| Email / alerts | Mailpit | SNS email (e-tickets logged) |
| Logs | `kubectl logs` | Fluent Bit → CloudWatch Logs (7 days) |
| URL | `http://matinee.local` (+ `argocd.`, `prometheus.`, `mailpit.matinee.local`) via the Windows hosts file | `https://<public-ip>/`, self-signed certificate; admin UIs only through SSM port forwarding |
| Running | When the laptop is on | 09:00–19:00 Asia/Dhaka on working days, no start on holidays (scheduled start/stop, ADR-069) |

Same bootstrap script, same manifests (Kustomize overlays differ only in image tags, replicas, URLs and secret source), same image tags: what passed DEV is what runs in PROD (ADR-012, 019).

## 4. DEV environment

- **VM** defined in the `Vagrantfile`: box Ubuntu 24.04, 4 vCPU, 7 GiB RAM (ADR-046), private network `192.168.56.10`. Provisioning runs `install-k3s.sh` with DEV variables. `vagrant destroy -f && vagrant up` rebuilds DEV from scratch (ADR-010). Measured 11 Dec (#661156): `vagrant up` 31 min 45 s to "Argo CD installed"; all 16 Argo CD applications Healthy after the images were downloaded (slow on the office network that day).
- **k3s** with its bundled Traefik (Gateway API provider on), ServiceLB, local-path storage, metrics-server and NetworkPolicy enforcement.
- **Jenkins** runs in Docker Compose on the same VM, outside the cluster, configured as code (JCasC, `ci/jenkins/`), jobs from the repo, polling GitHub (GitHub cannot reach the laptop). It pushes with the access key of the CI user `trainee-30246-matinee-user-ci` (ECR push/pull only), read from a file on the VM by JCasC (ADR-015, ADR-049, ADR-051).
- **Argo CD** (trimmed: no Dex, notifications or ApplicationSet controller) syncs `deploy/argocd/dev` (app of apps).
- DEV-only helpers: Mailpit (e-tickets and alert mail), admin HTTPRoutes for Argo CD, Prometheus and Mailpit. Grafana runs on the laptop, not in the VM (ADR-044).

## 5. PROD environment on AWS

```mermaid
flowchart TB
    user([Customer]) -->|443 / 80| sg
    subgraph aws["AWS us-east-1"]
      subgraph vpc["VPC trainee-30246-matinee-vpc-main"]
        subgraph pub["Public subnet trainee-30246-matinee-subnet-public-a"]
          sg["SG trainee-30246-matinee-sg-app<br/>in: 80, 443 only"]
          ec2["EC2 t3a.medium trainee-30246-matinee-ec2-app-01<br/>k3s · IMDSv2 · no SSH"]
          sg --- ec2
        end
        s3ep["S3 gateway endpoint"]
      end
      ecr[(ECR)]
      s3[(S3: iac-state · backup · data-raw)]
      ssm[(SSM Parameter Store)]
      cw[(CloudWatch Logs + alarms)]
      sns[(SNS email)]
      sched[EventBridge Scheduler<br/>start 09:00 / stop 19:00]
    end
    ec2 --> ecr
    ec2 --> s3ep --> s3
    ec2 --> ssm
    ec2 --> cw
    ec2 --> sns
    sched --> ec2
    ec2 -->|push daily file| dbx[(Databricks Free Edition)]
```

| Item | Design |
|---|---|
| Terraform | Terraform 1.16, AWS provider 6.75.0 (pinned exactly). `state-bootstrap` stack (local state) creates the versioned, encrypted, private buckets `trainee-30246-matinee-s3-iac-state` and `trainee-30246-matinee-s3-data-raw`, and the unversioned `trainee-30246-matinee-s3-backup` (14-day expiration, ADR-070), all with `prevent_destroy`, so destroying `prod` never touches them; `prod` stack uses it as backend with native S3 locking; provider `default_tags` sets the 5 tags (ADR-029) |
| Network | VPC `10.19.0.0/16` (assigned), one public subnet `10.19.1.0/24` in `us-east-1a`, internet gateway, own route table, free S3 gateway endpoint. No NAT gateway, Elastic IP or load balancer (not allowed) (ADR-014). Written to pass the academy IAM policies: tags in every create call, AWS's default route table and security group left untouched (ADR-048) |
| Security group | Inbound 80 and 443 only; no 22, no 6443; inline rules (ADR-048) |
| Admin access | SSM Session Manager (shell) and SSM port forwarding (`kubectl`, Argo CD, Prometheus for the laptop Grafana) (ADR-030) |
| Server | `t3a.medium`, Ubuntu 24.04 (pinned AMI), IMDSv2 required (hop limit 2), CPU credits `unlimited` (ADR-054; `standard` stalled the first boot at the 20 % baseline; extra CPU billed at $0.05/vCPU-h and watched daily), 2 GiB swap; first boot by user-data running the same `install-k3s.sh` as DEV, then `install-argocd.sh` with the deploy key from SSM, so the server comes up with the app from Git and no login (ADR-050, ADR-053) |
| Storage | gp3, 30 GB total: root 20 GB + data 10 GB at `/mnt/data` for all volumes (ADR-033; the academy policy allows gp3 ≤ 30 GB per volume); both encrypted (`aws/ebs`); the data volume survives a server rebuild (ADR-050) |
| Public IP | Auto-assigned, changes on each start; read with `aws ec2 describe-instances`; from Phase 3 a boot script sends it by SNS email (not to SSM: the boundary has no `ssm:PutParameter`, ADR-049) |
| Start / stop | EventBridge Scheduler, start 09:00 on the listed working days (no start on 25 Dec, ADR-069) and stop 19:00 Mon–Fri, Asia/Dhaka, calling the EC2 API as `role-scheduler` (ADR-056; in place since 11 Dec); k3s starts by itself and the app becomes healthy without manual steps (ADR-024) |
| Watchdog | Two CloudWatch alarms on the EC2 status checks: system check failed 2 min → recover to a healthy host; instance check failed 3 min → reboot; both send an SNS email when they fire and when they clear (ADR-064; AWS allows "recover" only on the system check) |
| Registry | ECR repo per component `trainee-30246-matinee-ecr-<component>`, tag immutability (`infra/terraform/prod/ecr.tf`). The repositories ask for scan on push, but the account's registry setting (shared, not ours to change) scans nothing, so Trivy in Jenkins is the image scan (ADR-075) |
| Buckets | `-s3-iac-state`, `-s3-backup` (14-day lifecycle), `-s3-data-raw` (never deleted); all private, block public access, SSE-S3 |

IAM roles (all with the 5 tags and boundary `BJIT-ACADEMY-YSD6-DEVOPS-CLOUD-TRAINEES-BOUNDARY`):

| Role | Used by | Allowed to |
|---|---|---|
| `trainee-30246-matinee-role-ec2` | The server, through the instance profile `trainee-30246-matinee-profile-ec2` | Pull from ECR; read own SSM parameters; write own log groups; publish to the alert topic; write backups; Session Manager; assume the export role |
| `trainee-30246-matinee-role-export` | Data export job | Write to the `data-raw` bucket; read the Databricks token |
| `trainee-30246-matinee-role-scheduler` | EventBridge Scheduler | Start/stop the instance |

IAM user (boundary + 5 tags): `trainee-30246-matinee-user-ci`, used by Jenkins with its own access key; ECR login + push/pull on the matinee repos only. It replaces the planned `role-ci` (ADR-049).

## 6. Kubernetes layout (both clusters)

| Namespace | Contents |
|---|---|
| `matinee` | The six services, data-generator and data-export CronJobs |
| `data` | PostgreSQL, MongoDB, Redis, RabbitMQ (own StatefulSets, official images, pinned), backup CronJobs (ADR-013) |
| `monitoring` | Prometheus, Alertmanager, node-exporter, kube-state-metrics, Fluent Bit (PROD). No Grafana in the clusters (ADR-044) |
| `argocd` | Argo CD (trimmed) |
| `argo-rollouts` | Argo Rollouts controller + Gateway API traffic-router plugin |
| `platform` | `matinee-gateway`, External Secrets (PROD); the DEV Sealed Secrets controller runs in `kube-system` |

- **Gateway (ADR-034):** Traefik bundled with k3s is the controller; routing is written with the Kubernetes Gateway API. One `Gateway` `matinee-gateway`; one `HTTPRoute` per public service (`/`, `/api/users`, `/api/catalog`, `/api/booking`). PROD adds an HTTPS listener with a self-signed certificate made at bootstrap and redirects HTTP → HTTPS (ADR-027).
- **Workloads:** requests and limits, liveness and readiness probes, non-root, read-only root FS, capabilities dropped, Pod Security Standard `restricted` enforced on `matinee` and `data` (a pod that breaks it is refused, ADR-071). booking-svc and catalog-svc run 2 replicas with a PodDisruptionBudget and an HPA.
- **Manifests:** Kustomize `base` + `overlays/{dev,prod}` for own apps; Helm charts with values in the repo for third-party tools (ADR-018).
- **Data stores** (ADR-013, ADR-047) reuse the init files already in `deploy/platform/` (database logins, Mongo login, RabbitMQ topology import) as ConfigMaps. Each store is one StatefulSet with one headless Service (`<store>.data.svc.cluster.local`), a volume on k3s local-path (PostgreSQL 2 GiB, MongoDB and RabbitMQ 1 GiB; Redis none), memory limits from §14, non-root with a read-only root filesystem, and light probes (`pg_isready`, TCP, `redis-cli`) with a 5-minute startup allowance so a first-start init is never interrupted. The RabbitMQ topology is imported by a Job. Proven in DEV on 8 Dec: Ready from empty in 142 s; data in PostgreSQL, MongoDB and the RabbitMQ queue survives deleting the pods.

## 7. Delivery: code to PROD

```mermaid
flowchart LR
    dev([Engineer]) -->|commit + PR| gh[(GitHub)]
    gh -->|poll| j[Jenkins]
    j -->|lint · unit · gitleaks · Semgrep · build · Trivy| j
    j -->|push :sha| ecr[(ECR)]
    j -->|commit tag → overlays/dev| gh
    gh -->|Argo CD DEV syncs| devk[DEV k3s]
    j -->|smoke tests| devk
    j -->|approval| j
    j -->|commit same tag → overlays/prod| gh
    gh -->|Argo CD PROD syncs| prodk[PROD k3s<br/>canary 20→50→100 %]
```

1. Pull request → reviewed and merged; branches are not built (ADR-057).
2. Merge to `main` → Jenkins runs gitleaks, lint, unit tests, Semgrep, Docker build and Trivy (a fixable HIGH/CRITICAL finding stops the build, ADR-066) for the changed services only, then pushes the image to ECR as `<git-short-sha>`: one job on `main`, each tool in its own pinned container (ADR-057).
3. Jenkins commits the tag to the DEV overlay; Argo CD DEV syncs; Jenkins waits for health and runs smoke tests.
4. Approval step in Jenkins ("Deploy <service> <sha> to PROD?").
5. Jenkins commits the **same tag** to the PROD overlay; Argo CD PROD syncs.
6. Argo Rollouts canary 20 % → 50 % → 100 % with Prometheus analysis after each step, on the canary pods only: 5xx share ≤ 5 %, p95 latency ≤ 2.5 s (notification-svc: failed messages ≤ 5 %), judged once there are 20 requests in 2 min (ADR-061). Public services shift traffic with HTTPRoute weights; internal services use replica-based canary. Failure → automatic abort back to the stable version; then `git revert` of the PROD commit (ADR-016, 017).

Rules: Jenkins never runs `kubectl` against PROD; PROD changes only through Git; Argo CD auto-sync with self-heal and prune; deploy-only commits trigger no build.

## 8. Secrets

| | DEV | PROD |
|---|---|---|
| Store | Sealed Secrets (only encrypted secrets in Git) | SSM Parameter Store SecureString `/trainee-30246/matinee/<name>` |
| Into the cluster | Sealed Secrets controller | External Secrets Operator 2.15.0 (`ClusterSecretStore aws-ssm`) using the instance role; values set by `scripts/put-prod-secrets.sh` (ADR-053) |
| Seen by the app | Kubernetes Secret (same name and keys in both) | Kubernetes Secret (same name and keys in both) |

Secrets: database passwords, MongoDB and RabbitMQ logins, JWT key pair, Databricks token. None in Git or images; gitleaks checks every build (ADR-020).

## 9. Observability

| Need | Design |
|---|---|
| Metrics | Prometheus (plain `prometheus` chart, ADR-060; 7-day retention capped at 1 GB, scrape 30 s) in both clusters: our five services' `/metrics`, RabbitMQ, container CPU/memory, node-exporter, kube-state-metrics |
| Dashboards | Grafana on the engineer's laptop (WSL, Docker), one datasource per environment: DEV directly, PROD through an SSM port forward (ADR-044). Prometheus and Alertmanager stay in each cluster, because canary analysis and alerts must work when the laptop is off. Dashboards: platform overview, one per service (rate, errors, duration), SLO, RabbitMQ queue depth |
| Logs | Fluent Bit → CloudWatch Logs `/trainee-30246/matinee/<service>`, 7 days (PROD) |
| Alerts | Alertmanager → SNS topic `trainee-30246-matinee-sns-alerts` (email, sent with the server's role, no key); DEV → Mailpit. Rules: a service with no answering pod, crash-looping pod, missing Deployment/StatefulSet pods, DLQ not empty, queue growing, disk > 80 %, memory > 90 % (server and container limit), failed job (ADR-062). Each alert, and each watchdog alarm, links to its entry in the operations runbook (`06-runbook.md` §7) |
| Server down | CloudWatch status-check alarm with auto-recover (in-cluster alerts die with the server) |
| SLO 1 | 99.5 % of booking API requests non-5xx, operating hours, 7-day window |
| SLO 2 | 95 % of booking API requests < 500 ms |
| SLO alerts | Multi-window burn-rate alerts generated with Sloth (7-day windows) into a plain rule file of the Prometheus chart, no operator (ADR-063); SLO dashboard in Grafana |

## 10. Backup and recovery

| Item | Design |
|---|---|
| Logical backups | CronJob `backup`, 18:30 Mon–Fri: `pg_dump` (users, bookings, payments) + `mongodump` (catalog) → `s3://trainee-30246-matinee-s3-backup/{postgres,mongo}/date=YYYY-MM-DD/`, kept 14 days; official `postgres`, `mongo` and `amazon/aws-cli:2.44.5` images; failure → `JobFailed` alert (ADR-070) |
| Volume snapshots | None scheduled (the boundary has no `ec2:CreateSnapshot`, ADR-049); a manual snapshot before risky changes |
| Not backed up | Redis (temporary holds), RabbitMQ in-flight messages |
| Restore | Suspended CronJob `restore` (label `backup`, so the backup's NetworkPolicies apply): a Job made from it downloads the chosen day's dumps, drops and recreates each chosen database with `pg_restore --create`, and replaces the catalog with `mongorestore --drop` (ADR-072) |
| Drills | Restore one database from S3; full rebuild (destroy → apply → Argo CD sync → restore), timed |
| Targets | RPO ≤ 24 h; RTO ≤ 30 min for a full rebuild. Measured 11 Dec (#661156): PROD rebuilt from code (network, server, volumes, roles) to 14 healthy applications in 12 min 07 s, with no manual step; the server-only rebuild earlier that day took 26 min 31 s. Measured 22 Dec (#661187): drill 1, the `bookings` database dropped and restored from S3 in 36 s (2 min 27 s outage), 0 rows lost; drill 2, full rebuild (21 resources) plus restore of all four stores, about 15 min from `terraform destroy` to all 19 applications Healthy with the data back (restore Job 52 s), 0 rows lost against a backup taken 9 min before |
| Runbook | `06-runbook.md`: access, start and stop, public IP, release, image re-scan and roll back, rebuild, dashboards and logs; for each alert what it means, what to check and what to do; the SLOs and how they are measured; secret rotation; the data job; stopping a service; a release that stops in DEV |
| Recovery plan | `07-recovery.md`: how to check, take and restore a backup; for each scenario (app pod, data store pod, consumer stopped, database lost, server hung, full rebuild, bad release, failed backup) how it is detected, the steps, RTO and RPO; the drill and failure-test results against the targets. Not covered: loss of the AWS region or account |
| Failure tests | Kill app pods, PostgreSQL pod, RabbitMQ; stop notification-svc while bookings continue; reboot the server; bad release. Measured 23 Dec (#661188), no booking lost in any test: app pod 1 request lost (2 pods) or 6.5 s (1 pod); PostgreSQL 18.3 s; notification-svc stopped: bookings continued and the waiting events were delivered within 38 s of it coming back; RabbitMQ: bookings continued, outbox empty after 32 s; reboot 105 s, all healthy in about 4 min; bad release rolled back in about 90 s (#661171). Re-test after the #664523 fixes: seat map 503, no 500, with PostgreSQL down; each outbox event sent once. Report `07-recovery.md` §3.1 |

## 11. Security

- Only 80/443 public; Kubernetes API, Argo CD and Prometheus private (SSM port forwarding).
- NetworkPolicies in `matinee` and `data` (ADR-071): every connection in and out is denied, then each component gets only what it uses. Traefik reaches the four public services; Prometheus reaches `/metrics`; only booking-svc may call payment-svc; each database accepts only its own services (and the backup Job); the backup and data-export Jobs may reach the instance metadata service and HTTPS outside the private ranges (S3, STS, SSM, Databricks). Proven 21 Dec in DEV and PROD: a test pod without a role reaches none of the services or stores; the same pod labelled as booking-svc reaches exactly booking-svc's dependencies; a pod that runs as root is refused by Pod Security; bookings, e-tickets, scraping, seed, the scheduled data export and the scheduled backup to S3 keep working (`scripts/check-network-policies.sh`).
- Per-service database logins; JWT private key only in user-svc.
- Least-privilege IAM roles with the boundary; no SSH; IMDSv2; private, encrypted buckets.
- Supply chain: pinned images, Trivy (a fixable HIGH/CRITICAL finding fails the build, ADR-066), Semgrep, gitleaks, immutable ECR tags. ECR itself scans nothing (the account's registry setting); the PROD tags are scanned again with Trivy before a release (ADR-075).
- Third-party namespaces (`argo-rollouts`, `kube-system`, `monitoring`, `platform`; `argocd` has its chart's own policies) have no NetworkPolicies of ours. Nothing in them is reachable from outside (80/443 reach only Traefik; the Prometheus node port is closed by the security group); a pod there could use `role-ec2` through the metadata service, an accepted risk (ADR-075).
- Review 23 Dec (#661191): the 3 roles and the CI user have the boundary, the 5 tags, one inline policy each and nothing attached (CI key from 10 Dec); `terraform plan` shows no changes; the security group allows only 80 and 443; the 3 buckets block public access and use SSE-S3; all 13 SSM parameters are SecureString; gitleaks over the whole history (103 commits, merges carry no content of their own) finds no leak; Trivy (vulnerabilities and secrets) finds no fixable HIGH/CRITICAL in the 8 PROD images.
- Data privacy: exports carry user IDs only; card numbers never stored (last 4 digits only).

## 12. Data flow (must-have 8)

```mermaid
flowchart LR
    gen[data-generator CronJob] -->|public API| app[booking / catalog]
    app --> pg[(PostgreSQL bookings)]
    exp[data-export CronJob<br/>18:00 Mon–Fri] -->|read-only login| pg
    exp -->|CSV, never edited| raw[(S3 data-raw<br/>date=YYYY-MM-DD)]
    exp -->|Files API| vol[(Databricks volume)]
    exp -->|run job with date| job[Databricks job]
    job --> bronze[bronze] --> silver[silver<br/>MERGE + checks] --> gold[gold] --> dash[AI/BI dashboard]
    job -->|failure email| mail([Client])
```

- Incremental by `updated_at`, one folder per day, plus a manifest with row counts and sums; raw files are written only if new (S3 conditional write); the same files are pushed to Databricks (Free Edition cannot read S3) (ADR-025, ADR-065). 18:00, after the data generator's last run.
- Checks on every run: not empty, no duplicate `booking_id`, required fields, sensible values, totals match the export; any failure fails the job and emails the client.
- Re-run or backfill any day with the `date` parameter; MERGE keeps it idempotent; silver/gold can be rebuilt from raw.
- Jobs, tables and dashboard defined as a Databricks Asset Bundle in `data/databricks`; token in SSM `/trainee-30246/matinee/databricks-token`, read by the export with role-export. In DEV the CronJob is suspended and a manual run keeps the files in its pod (ADR-065).

## 13. Naming and tags

| Thing | Pattern / value |
|---|---|
| AWS names | `trainee-30246-matinee-<type>-<role>[-<nn>]`, e.g. `trainee-30246-matinee-ec2-app-01` |
| Tags (every resource) | `Name`, `Owner=trainee-30246`, `Project=matinee`, `Environment=prod`, `CostCenter=bjit-academy-ysd6-devops-cloud-final-project` |
| Log groups / parameters | `/trainee-30246/matinee/<name>` |
| Image tag | 7-character git SHA |
| Kubernetes | Service name as resource name; `app.kubernetes.io/*` labels |

## 14. Capacity (PROD, ~3.6 GiB usable)

| Component | Memory target |
|---|---|
| OS + k3s + Traefik + CoreDNS + metrics-server | ~650 MiB |
| Argo CD (trimmed) + Argo Rollouts | ~450 MiB |
| External Secrets | ~80 MiB |
| PostgreSQL / MongoDB / Redis / RabbitMQ | 256 / 384 / 64 / 256 MiB |
| Application services | ~450 MiB |
| Prometheus + Alertmanager + exporters + Fluent Bit | ~550 MiB |
| **Total** | **~3.15 GiB** (measured in W2; Grafana runs on the laptop, ADR-044) |

Measured on PROD, 11 Dec, after a rebuild from code and before monitoring (#661156): node 2764 MiB (71 %); Argo CD application controller 235 MiB, MongoDB 117, RabbitMQ 86, PostgreSQL 55, External Secrets 119 for 3 pods. CPU ~22 % of the instance in steady state. About 1.1 GiB is left, which is not enough for a full Prometheus stack: Week 3 plans CloudWatch metrics and alarms for PROD (ARCHITECTURE.md §9).

Local measurement before that: the whole app with its data stores uses ~530 MiB. In DEV k3s (8 Dec) the four data stores use ~220–250 MiB together (PostgreSQL 24, MongoDB 103, RabbitMQ 87–122, Redis 3–7 MiB).

## 15. Versions pinned so far

| Component | Version |
|---|---|
| Go | 1.27.5 |
| Node.js | 24.23.0 |
| Python | 3.14.11 |
| PostgreSQL | 18.7 |
| MongoDB | 8.0.38 |
| Redis | 8.12.0 |
| RabbitMQ | 4.4.1 |
| k3s | v1.37.3+k3s1 |
| Traefik | 3.7.19 in k3s (bundled); compose still v3.8.0, to be aligned |
| Gateway API CRDs | v1.6.3, standard channel, installed by `install-k3s.sh` (k3s's own chart skipped, ADR-055) |
| Argo CD | v3.6.4 (Helm chart 10.20.6, installed as a k3s HelmChart) |
| Argo Rollouts | v1.10.2 |
| Argo Rollouts Gateway API plugin | v0.18.0 (image `ghcr.io/argoproj-labs/rollouts-plugin-trafficrouter-gatewayapi`, pinned by digest) |
| External Secrets Operator (PROD) | Helm chart 2.15.0 |
| Sealed Secrets (DEV) | Helm chart 2.22.0 (controller 0.41.2) |
| ECR credential provider (PROD) | v1.37.1 |
| AWS CLI on the server | 2.43.6 |
| Jenkins (DEV VM) | 2.580.3 |
| Terraform / AWS provider | 1.16 / 6.75.0 |
| Vagrant box (DEV VM) | bento/ubuntu-24.04 202510.26.0 |

Every version is pinned in the file that installs it; the final list is delivered with version 2 at Checkpoint 4.

## 16. Open items

| Item | Needed by |
|---|---|
| ~~Second EBS volume allowed within the 30 GB limit (ADR-033)~~ Done 9 Dec: allowed (policy checks gp3 ≤ 30 GB per volume) | W2 |
| ~~Assigned VPC CIDR~~ Done 9 Dec: `10.19.0.0/16` | W2 |
| Boundary allows `sts:AssumeRole` between own roles, Scheduler role, SNS email (ADR-031). Read 9 Dec: all three allowed by the policies; AssumeRole confirmed in use 9 Dec (#661149), Scheduler and SNS in Phase 3. The boundary rules out the public IP in SSM, EBS snapshots and `role-ci`: ADR-049, accepted 10 Dec | W2 (9 Dec) |
| ~~k3s Traefik supports Gateway API standard channel; CRDs bundled or installed separately~~ Done 7 Dec: supported; CRDs installed by `install-k3s.sh`. 11 Dec: k3s v1.37 does ship its own CRD chart, but it fails and retries forever, so it is skipped (ADR-055) | W2 |

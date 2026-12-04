# Matinee — Work Breakdown Structure (WBS)

Version 1.0, Checkpoint 1 (Fri 4 Dec 2026). The WBS lists **what** is delivered, grouped by deliverable. **When** it happens is in the [Project Plan](PROJECT_PLAN.md); the day-to-day tickets are in the [Redmine plan](REDMINE_PLAN.md) (Epic `W<n>` = week).

```mermaid
flowchart TB
    root["Matinee production platform"]
    root --> p1["1 Plan"]
    root --> p2["2 Application"]
    root --> p3["3 DEV platform"]
    root --> p4["4 PROD infrastructure"]
    root --> p5["5 Kubernetes & GitOps"]
    root --> p6["6 Release pipeline"]
    root --> p7["7 Observability"]
    root --> p8["8 Reliability & recovery"]
    root --> p9["9 Security"]
    root --> p10["10 Data flow"]
    root --> p11["11 Cost"]
    root --> p12["12 Handover & close"]
```

| WBS | Work package | Deliverable / done when | Must-have | Week |
|---|---|---|---|---|
| **1** | **Plan** | | Plan | W1 |
| 1.1 | Kickoff | Selection-sheet row, private repo with the lead as collaborator, Redmine project | — | W1 |
| 1.2 | Requirements & scope | BRD | — | W1 |
| 1.3 | Schedule & breakdown | WBS, Project Plan, Redmine plan (Epic per week) | — | W1 |
| 1.4 | Architecture | Technical Specification v1, architecture diagram v1, decision records | — | W1 |
| 1.5 | Access spikes | AWS key + MFA, region chosen; Terraform creates the state and raw-data buckets; Databricks path tested once (export → S3 → volume → job) | 2, 8 | W1 |
| **2** | **Application** | | — | W1 |
| 2.1 | Services | frontend, user-, catalog-, booking-, payment-, notification-svc with health, metrics, JSON logs, tests | — | W1 |
| 2.2 | Data generator | Realistic bookings through the public API | 8 | W1 |
| 2.3 | Container images | Multi-stage, non-root, pinned Dockerfile per component; app runs locally | 3 | W1 |
| **3** | **DEV platform** | | 1, 2, 3 | W2 |
| 3.1 | Bootstrap script | `install-k3s.sh` shared by DEV and PROD; Traefik Gateway API | 2 | W2 |
| 3.2 | DEV VM | Vagrantfile; `vagrant destroy/up` rebuilds DEV | 1, 2 | W2 |
| 3.3 | Data stores | PostgreSQL, MongoDB, Redis, RabbitMQ StatefulSets with init | 3 | W2 |
| **4** | **PROD infrastructure** | | 1, 2 | W2 |
| 4.1 | State & network | Terraform state bucket; VPC, public subnet, IGW, S3 endpoint, SG 80/443 | 2, 7 | W2 |
| 4.2 | Compute & IAM | `t3a.medium`, gp3 volumes, instance role and other roles with the boundary | 1, 7 | W2 |
| 4.3 | Supporting services | ECR repos, S3 buckets, SSM parameters, SNS topic, EventBridge start/stop | 2, 9 | W2 |
| **5** | **Kubernetes & GitOps** | | 3 | W2 |
| 5.1 | App manifests | Kustomize base + DEV/PROD overlays, HTTPRoutes | 3 | W2 |
| 5.2 | Secrets | Sealed Secrets (DEV), SSM + External Secrets (PROD) | 7 | W2 |
| 5.3 | Argo CD | Argo CD in both clusters, app-of-apps per environment | 2, 4 | W2 |
| **6** | **Release pipeline** | | 4 | W2–W3 |
| 6.1 | Jenkins | Jenkins on the DEV VM as code (JCasC); images pushed to ECR | 4 | W2 |
| 6.2 | Checks | Lint, unit tests, gitleaks, Semgrep, Trivy per changed service | 4, 7 | W3 |
| 6.3 | Promotion | Same tag DEV → smoke test → approval → PROD | 4 | W3 |
| 6.4 | Progressive delivery | Argo Rollouts canary with analysis; automatic rollback shown | 4 | W3 |
| **7** | **Observability** | | 5 | W3 |
| 7.1 | Metrics & dashboards | Prometheus, Grafana dashboard per service | 5 | W3 |
| 7.2 | Logs | Fluent Bit → CloudWatch Logs (7 days) | 5 | W3 |
| 7.3 | Alerts & SLO | Alertmanager → SNS / Mailpit, SLO burn-rate alerts, EC2 status-check watchdog | 5 | W3 |
| **8** | **Reliability & recovery** | | 6 | W4 |
| 8.1 | Backups | `pg_dump` + `mongodump` to S3; EBS snapshots with pruning | 6 | W4 |
| 8.2 | Restore & rebuild | Database restore drill, full rebuild drill; RTO/RPO measured | 6 | W4 |
| 8.3 | Failure tests | Pod, database, queue, consumer, reboot and bad-release tests recorded | 6 | W4 |
| **9** | **Security** | | 7 | W4 |
| 9.1 | Network | Default-deny NetworkPolicies, only 80/443 public, admin UIs private | 7 | W4 |
| 9.2 | Workloads & access | PSS `restricted`, least-privilege IAM, per-service logins | 7 | W4 |
| 9.3 | Review | No secrets in Git history, image scan report | 7 | W4 |
| **10** | **Data flow** | | 8 | W3–W4 |
| 10.1 | Export | Daily export CronJob → S3 raw → Databricks volume | 8 | W3 |
| 10.2 | Processing | Asset Bundle: bronze → silver (MERGE, checks) → gold | 8 | W3 |
| 10.3 | Report & proofs | Dashboard; failure email; re-run, backfill, rebuild from raw | 8 | W4 |
| **11** | **Cost** | Cost report (now and per month); start/stop schedule; checks twice a week | 9 | W2–W4 |
| **12** | **Handover & close** | | 10 | W4–W5 |
| 12.1 | Documents | Operations Runbook, Recovery Plan and Test Report, Cost Report, final Technical Specification, decision records | 10 | W4 |
| 12.2 | Release | Tag `v1.0.0`, release declaration, slides (≤ 8) | All | W5 |
| 12.3 | Presentation & clean-up | Live demo, live destroy, proof nothing is billable, reflection, tickets closed | All | W5 |

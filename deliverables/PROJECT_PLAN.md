# Matinee — Project Plan

Version 1.0, Checkpoint 1 (Fri 4 Dec 2026). Requirements and scope are in the [BRD](BRD.md), the breakdown in the [WBS](WBS.md), the architecture and tool details in the [Technical Specification v1](TECH_SPEC_v1.md), and every ticket in the [Redmine plan](REDMINE_PLAN.md).

---

## 1. Approach

Build the platform in layers, each standing on the one before it:

**application → containers → DEV cluster → PROD infrastructure → GitOps → release pipeline → observability → reliability, security, data → handover**

Each week ends with a client checkpoint, so each week delivers one visible, demonstrable result. Work shown at a checkpoint must keep working afterwards.

## 2. Milestones

| Date | Milestone | What the client sees | Must-haves |
|---|---|---|---|
| Tue 1 Dec | Kickoff | Application chosen, private repo with app code only, Redmine project | — |
| **Fri 4 Dec** | **Checkpoint 1 — Plan approved** | App running locally; BRD, WBS, Project Plan, Tech Spec v1; Redmine plan; Databricks path tested | Plan |
| **Fri 11 Dec** | **Checkpoint 2 — Platform live** | App in DEV (VM) and PROD (AWS), both built from code, on Kubernetes, tagged and named by the rules | 1–3 |
| **Fri 18 Dec** | **Checkpoint 3 — Safe changes, visible health** | A change reaching PROD automatically with approval; bad release rolled back; dashboards, alerts, measured SLO | 4–5 |
| **Thu 24 Dec** | **Checkpoint 4 — Ready for handover** | Backups and restore, failure tests, security, daily report, cost, handover documents | 6–10 |
| Mon 28 Dec | Feature freeze | Only fixes, documents and clean-up | — |
| Tue 29 Dec | Final freeze | `v1.0.0` tagged; release declaration and slides on Redmine | — |
| Wed 30 Dec | Final presentation | Live demo, Q&A, live destroy, clean-up proof, reflection | All |

No work on Wed 16 Dec (Victory Day) and Fri 25 Dec (Christmas); the server is stopped before both.

## 3. Schedule

```mermaid
gantt
    title Matinee — December 2026
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    excludes weekends, 2026-12-16, 2026-12-25

    section W1 Plan
    Application and images          :done, w1a, 2026-12-01, 2d
    Plan documents and Redmine plan :w1b, 2026-12-03, 2d
    AWS access and data path        :w1c, 2026-12-03, 2d
    Checkpoint 1                    :milestone, cp1, 2026-12-04, 0d

    section W2 Platform live
    DEV VM and k3s                  :w2a, 2026-12-07, 2d
    PROD infrastructure (Terraform) :w2b, 2026-12-08, 2d
    Manifests, Argo CD, Jenkins     :w2c, 2026-12-10, 2d
    Checkpoint 2                    :milestone, cp2, 2026-12-11, 0d

    section W3 Safe changes
    Pipeline, promotion, canary     :w3a, 2026-12-14, 3d
    Monitoring, alerts, SLO         :w3b, 2026-12-14, 4d
    Daily data flow starts          :w3c, 2026-12-17, 2d
    Checkpoint 3                    :milestone, cp3, 2026-12-18, 0d

    section W4 Handover ready
    Backups, restore, failure tests :w4a, 2026-12-21, 3d
    Security hardening              :w4b, 2026-12-21, 3d
    Data proofs                     :w4c, 2026-12-21, 2d
    Cost report and documents       :w4d, 2026-12-22, 3d
    Checkpoint 4                    :milestone, cp4, 2026-12-24, 0d

    section W5 Freeze
    Fixes and rehearsal             :w5a, 2026-12-28, 1d
    Final freeze, release, slides   :w5b, 2026-12-29, 1d
    Presentation and clean-up       :w5c, 2026-12-30, 1d
```

| Week | Epic | Working days | Capacity |
|---|---|---|---|
| W1 | Plan the engagement and run the application locally | 1–4 Dec (4) | ~32 h |
| W2 | Put the platform live in DEV and PROD | 7–11 Dec (5) | ~40 h |
| W3 | Ship changes safely and see the platform's health | 14, 15, 17, 18 Dec (4) | ~32 h |
| W4 | Make the platform ready for handover | 21–24 Dec (4) | ~32 h |
| W5 | Freeze, present and hand over | 28–30 Dec (3) | ~24 h |

## 4. How each must-have will be proven

| # | Must-have | Proof shown to the client |
|---|---|---|
| 1 | DEV and PROD | App opened in DEV (`http://matinee.local`) and PROD (`https://<public-ip>/`), same image tags |
| 2 | Everything as code | `vagrant destroy -f && vagrant up` and `terraform destroy && terraform apply` return a working platform; tags and names checked in the console |
| 3 | Kubernetes | `kubectl get pods -A` in both clusters; Argo CD shows every app Synced/Healthy |
| 4 | Safe releases | One commit → Jenkins checks → DEV → approval → PROD canary; a broken release aborted and rolled back with no downtime |
| 5 | Health and alerts | Grafana per service; a service stopped on purpose → alert email; SLO dashboard |
| 6 | Backup and recovery | Restore of one database from S3; full rebuild timed; failure-test table with results; RTO/RPO stated |
| 7 | Security | Security group with 80/443 only; NetworkPolicies; secrets only in SSM / Sealed Secrets; scan reports |
| 8 | Data report | Job run history over several days; dashboard; failure email; same-day re-run gives the same numbers; rebuild from raw |
| 9 | Cost | Cost Explorer filtered by `Owner = trainee-30246`; cost report |
| 10 | Documents | Runbook, recovery plan, cost report, final tech spec, ADRs in `docs/` |

## 5. Tool choices

Every choice has a decision record in [DECISIONS.md](../docs/DECISIONS.md).

| Need | Choice | Why | Considered | ADR |
|---|---|---|---|---|
| DEV host | Vagrant + VirtualBox VM (Ubuntu 24.04) | A real VM rebuilt from code, mirrors the PROD host | WSL2, Multipass | 010 |
| Kubernetes | k3s (DEV and PROD) | Lightest certified Kubernetes; fits one 4 GiB server | EKS (not allowed), kubeadm, MicroK8s | 011, 012 |
| Gateway | Traefik (bundled) + Gateway API | Standard routing API, exact canary weights, nothing extra to install | Ingress, NGINX Gateway Fabric | 034 |
| Infrastructure as code | Terraform, S3 state with native locking | Industry standard, state off the laptop | CloudFormation | 029 |
| CI | Jenkins in Docker on the DEV VM | Known tool; separate from the clusters | GitHub Actions | 015 |
| CD | Argo CD (GitOps) in both clusters | PROD API never exposed; every deploy is a commit | Jenkins `kubectl`, Flux | 016 |
| Progressive delivery | Argo Rollouts canary + analysis | Automatic, metric-based rollback | Rolling update, Flagger | 017 |
| Manifests | Kustomize (own apps), Helm (third-party) | Plain YAML for own apps | Helm everywhere | 018 |
| Registry | ECR, immutable tags | Same image DEV → PROD | Rebuild per env | 019 |
| Secrets | SSM + External Secrets (PROD), Sealed Secrets (DEV) | No secrets in Git or images | SOPS, plain Secrets | 020 |
| Monitoring | Prometheus, Grafana, Alertmanager; Fluent Bit → CloudWatch | Needed for canary analysis and SLOs; logs off the node | Loki, CloudWatch only | 021, 022 |
| Backups | `pg_dump` / `mongodump` to S3 + EBS snapshots | Restore anywhere, fast volume restore | Velero | 023 |
| Start/stop | EventBridge Scheduler | No code, time-zone aware | Lambda | 024 |
| Data | Export CronJob → S3 raw → Databricks (push) | Matches Free Edition limits; raw kept | Pull from S3 (not possible) | 025 |

## 6. Risks

| Risk | Impact | Likelihood | Response |
|---|---|---|---|
| 4 GiB RAM on the PROD server is not enough for everything | Pods evicted, checkpoint demo fails | Medium | Memory budget per component (Tech Spec §9); measured in W2; Grafana already runs on the laptop, not on the server (ADR-044); 2 GiB swap |
| Single server = single point of failure | Full outage on server failure | Low | Status-check auto-recover, rebuild from code < 30 min, documented as known limit |
| VirtualBox slow on top of Hyper-V | DEV work slows down | Medium | Check speed on day 1 of W2; fallback Vagrant Hyper-V provider |
| Trainee boundary blocks a needed permission (AssumeRole, Scheduler, SNS) | Feature redesign late | Medium | Buckets proven from Terraform in W1; roles and AssumeRole proven with the first server in W2 (9 Dec); ask the trainer with the exact error |
| Databricks Free Edition quota or outage | Data flow late | Medium | Path tested in W1; one small run per day; runs start in W3 to build history |
| Public IP changes on every start | Demo URL changes | High | Boot script writes the IP to SSM and SNS; documented in the runbook |
| CI runs only when the laptop is on | No builds when away | High | Accepted; laptop on during working hours |
| One engineer, tight 20 days | Checkpoint slips | Medium | One visible goal per week; blockers raised the same day; scope kept to the must-haves |
| Leaked secret | Security incident | Low | gitleaks in CI, git-ignored `.env`, rotate at once and report |

## 7. Cost estimate

About **13–16 USD per month** (~220 running hours): EC2 compute ~8–10, EBS 30 GB ~2.5–3, public IPv4 ~1.1, snapshots/S3/ECR/CloudWatch/SNS/Lambda ~1–2. The server runs 09:00–19:00 Mon–Fri only; Cost Explorer checked twice a week (filter `Owner = trainee-30246`); everything destroyed at handover.

## 8. Engineering standards

| Topic | Standard |
|---|---|
| Repository | One private GitHub monorepo: `services/`, `tools/`, `data/`, `deploy/`, `infra/`, `ci/`, `docs/` |
| Branching | Short-lived branches from `main`, merged by pull request: `<type>/RM-<ticket>-<short-desc>` (e.g. `feature/RM-659341-implement-booking-service`); no force push, no history rewrite (ADR-028, 039) |
| Commits | `refs #<ticket> <summary>`, every commit linked to a Redmine ticket, reference first |
| Naming (AWS) | `trainee-30246-matinee-<type>-<role>[-<nn>]`; tags `Name`, `Owner`, `Project`, `Environment`, `CostCenter` on every resource |
| Versioning | Image tag = 7-character git SHA (immutable); release tags `vMAJOR.MINOR.PATCH`, final `v1.0.0` on 29 Dec |
| Code | Pinned versions (no `latest`), non-root read-only containers, `/healthz` `/readyz` `/metrics`, JSON logs, unit tests in every service |
| Decisions | Every important choice gets a decision record: problem, options, decision, why, consequences |

## 9. Way of working

| When | What |
|---|---|
| Start of day | Pick today's tasks in Redmine, set them In Progress, note blockers |
| During | Short notes on the ticket: what was done, found, decided |
| End of day | Code pushed, time logged on tasks, evidence attached, finished tasks closed, PROD server stopped |
| Blocked | `BLOCKED:` note with what was tried, raised with the client the same day |
| Before each checkpoint | Evidence page with links in Redmine |

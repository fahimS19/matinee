# Matinee — Project Plan

Version 1.1, Mon 7 Dec 2026 (v1.0: Checkpoint 1, Fri 4 Dec). v1.1 follows the schedule change of 4 Dec: Checkpoint 4 and the final freeze are both on Thu 24 Dec, 17:00, the presentations are on Mon 28 / Tue 29 Dec, and there are 19 working days. W1 tickets still open on 4 Dec are carried over to 7 Dec. Requirements and scope are in the [BRD](01-brd.md), the breakdown in the [WBS](02-wbs.md), the architecture and tool details in the [Technical Specification v1](04-technical-specification.md), and every ticket in the [Redmine plan](redmine-plan.md).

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
| Mon 7 – Tue 8 Dec | Checkpoint 1 follow-up | Review items closed: Tech Spec v1 published, data test with dated S3 object / volume file / job run, W2–W5 plan in Redmine, evidence page | Plan |
| **Thu 24 Dec, 17:00** | **Checkpoint 4 — Ready for handover + final freeze** | Backups and restore, failure tests, security, daily report, cost, handover documents; `v1.0.0` tagged; release declaration and slides on Redmine. No changes afterwards | 6–10 |
| Mon 28 or Tue 29 Dec | Final presentation (order shared after CP4) | Platform running before the slot; live demo, Q&A, live destroy; clean-up proof and reflection the same day | All |

No work on Wed 16 Dec (Victory Day) and Fri 25 Dec (Christmas); the server is stopped before both.

## 3. Schedule

```mermaid
gantt
    title Matinee — December 2026
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    excludes weekends, 2026-12-16, 2026-12-25

    section W1 Plan
    Application and images          :done, w1a, 2026-12-02, 2d
    Plan documents                  :done, w1b, 2026-12-04, 1d
    AWS access                      :done, w1c, 2026-12-04, 1d
    Checkpoint 1                    :milestone, cp1, 2026-12-04, 0d
    Carry-over (demo, data test, Redmine plan) :w1d, 2026-12-07, 1d

    section W2 Platform live
    DEV k3s script, VM, data stores :w2a, 2026-12-07, 2d
    PROD Terraform (net, EC2, ECR)  :w2b, 2026-12-08, 2d
    Jenkins, Kustomize, Argo CD     :w2c, 2026-12-09, 3d
    Checkpoint 2                    :milestone, cp2, 2026-12-11, 0d

    section W3 Safe changes
    Pipeline, promotion, canary     :w3a, 2026-12-14, 3d
    Monitoring, alerts, SLO         :w3b, 2026-12-14, 4d
    Daily data flow starts          :w3c, 2026-12-17, 2d
    Documents to guideline names    :w3d, 2026-12-14, 1d
    Checkpoint 3                    :milestone, cp3, 2026-12-18, 0d

    section W4 Handover and freeze
    Backups, restore, failure tests :w4a, 2026-12-21, 3d
    Security hardening              :w4b, 2026-12-21, 3d
    Data proofs                     :w4c, 2026-12-22, 1d
    Cost report and documents       :w4d, 2026-12-23, 2d
    Release check, tag, declaration :w4e, 2026-12-24, 1d
    Checkpoint 4 and final freeze   :milestone, cp4, 2026-12-24, 0d

    section W5 Handover
    Present, destroy, clean up      :w5a, 2026-12-28, 1d
```

| Week | Epic | Working days | Planned | Capacity |
|---|---|---|---|---|
| W1 | Plan the engagement and run the application locally | 1–4 Dec (4), carry-over and document move 7 Dec | 9.08 h | ~32 h |
| W2 | Put the platform live in DEV and PROD | 7–11 Dec (5) | 37 h + 3 h from W1 on 7 Dec | 40 h |
| W3 | Ship changes safely and see the platform's health | 14, 15, 17, 18 Dec (4) | 32 h | 32 h |
| W4 | Make the platform ready for handover and freeze the release | 21–24 Dec (4, freeze 24 Dec 17:00) | 32 h + 2 h added 23 Dec (#664523) | 32 h |
| W5 | Present and hand over | 28 or 29 Dec (1, by the presentation order) | 3 h | presentation day |

Every working day has an 8-hour slot and is planned at exactly 8 h of task estimates (day-by-day list in the [Redmine plan](redmine-plan.md#daily-load)); working longer is possible but not planned on. To fit two lost days and the W1 slip, some estimates were trimmed and the Argo CD task was split into DEV and PROD. The document move (1.3.5) was brought forward from 14 to 7 Dec; the DEV VM task gave up 1 h and the monitoring task took it, so both days stay at 8 h. The W5 bar shows 28 Dec; it moves to 29 Dec if the slot is on Tuesday.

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

Every choice has a decision record in [docs/adr/](adr/README.md).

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
| Backups | `pg_dump` / `mongodump` to S3 (no EBS snapshots: academy boundary, ADR-049) | Restore anywhere, including a rebuilt server | Velero | 023, 049 |
| Start/stop | EventBridge Scheduler | No code, time-zone aware | Lambda | 024 |
| Data | Export CronJob → S3 raw → Databricks (push) | Matches Free Edition limits; raw kept | Pull from S3 (not possible) | 025 |

## 6. Risks

| Risk | Impact | Likelihood | Response |
|---|---|---|---|
| 4 GiB RAM on the PROD server is not enough for everything | Pods evicted, checkpoint demo fails | Medium | Memory budget per component (Tech Spec §9); measured in W2; Grafana already runs on the laptop, not on the server (ADR-044); 2 GiB swap |
| Single server = single point of failure | Full outage on server failure | Low | Status-check auto-recover, rebuild from code < 30 min, documented as known limit |
| VirtualBox slow on top of Hyper-V | DEV work slows down | Medium | Check speed on day 1 of W2; fallback Vagrant Hyper-V provider |
| Trainee boundary blocks a needed permission (AssumeRole, Scheduler, SNS) | Feature redesign late | Medium | Buckets proven with the first Terraform run (8 Dec); roles and AssumeRole proven with the first server in W2 (9 Dec); ask the trainer with the exact error |
| Databricks Free Edition quota or outage | Data flow late | Medium | Path tested in W1; one small run per day; runs start in W3 to build history |
| Public IP changes on every start | Demo URL changes | High | Boot script writes the IP to SSM and SNS; documented in the runbook |
| CI runs only when the laptop is on | No builds when away | High | Accepted; laptop on during working hours |
| One engineer, tight 19 days | Checkpoint slips | Medium | One visible goal per week; blockers raised the same day; scope kept to the must-haves |
| Every day is planned at the full 8 h, so there is no slack | One overrun day pushes the next ones | Medium | Carry-over closed first on 7 Dec. SNS, schedule and backup bucket moved out of W2 to where they are first used. An overrun is caught up the same evening or the next morning and noted on the ticket; if a checkpoint item is at risk, raise it with the client the same day |
| Checkpoint 4 and final freeze on the same day (24 Dec, 17:00) | Release declaration or slides late, or a last change after the freeze | High | Documents kept up to date after every change, so 24 Dec is only checks, numbers, tag and submission; tag by 16:00 to leave a margin |
| Presentation slot unknown until after Checkpoint 4 | Platform not running in time on the day | Low | W5 tasks are dated 28 Dec and moved to 29 Dec if needed; the platform is started first thing on the day |
| Leaked secret | Security incident | Low | gitleaks in CI, git-ignored `.env`, rotate at once and report |

## 7. Cost estimate

About **13–16 USD per month** (~220 running hours): EC2 compute ~8–10, EBS 30 GB ~2.5–3, public IPv4 ~1.1, S3/ECR/CloudWatch/SNS ~1–2. The server runs 09:00–19:00 Mon–Fri only; Cost Explorer checked twice a week (filter `Owner = trainee-30246`); everything destroyed at handover.

## 8. Engineering standards

| Topic | Standard |
|---|---|
| Repository | One private GitHub monorepo: `services/`, `tools/`, `data/`, `deploy/`, `infra/`, `ci/`, `docs/` |
| Branching | Short-lived branches from `main`, merged by pull request: `<type>/RM-<ticket>-<short-desc>` (e.g. `feature/RM-659341-implement-booking-service`); no force push, no history rewrite (ADR-028, 039) |
| Commits | `refs #<ticket> <summary>`, every commit linked to a Redmine ticket, reference first |
| Naming (AWS) | `trainee-30246-matinee-<type>-<role>[-<nn>]`; tags `Name`, `Owner`, `Project`, `Environment`, `CostCenter` on every resource |
| Versioning | Image tag = 7-character git SHA (immutable); release tags `vMAJOR.MINOR.PATCH`, final `v1.0.0` on 24 Dec (final freeze, 17:00) |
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

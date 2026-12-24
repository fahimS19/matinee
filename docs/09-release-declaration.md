# Matinee — Release Declaration v1.0.0

What is delivered, what runs in PROD, how well it works, what it costs and what is still open, frozen at the final
freeze. Nothing in the repository or in PROD changes after it; the only actions left are the start and stop
schedule and the destroy at handover (`08-cost-report.md` §5).

| | |
|---|---|
| Release | `v1.0.0` |
| Git tag | `v1.0.0` on `main`, on the commit that adds this document |
| Freeze | Thu 24 Dec 2026, 17:00 Asia/Dhaka |
| Environment | PROD: AWS `us-east-1`, one `t3a.medium` server running k3s, deployed by Argo CD from `main` |
| Address | `https://<public-ip>/` (the address changes at every start: `06-runbook.md` §3; self-signed certificate) |
| Hours | 09:00–19:00 Asia/Dhaka on working days (start and stop schedule) |
| Contractor | Fahim Ahmed, DevOps engineer (trainee `30246`) |
| Documents | [BRD](01-brd.md) · [Technical Specification v2.0](04-technical-specification.md) · [Runbook](06-runbook.md) · [Recovery Plan and Test Report](07-recovery.md) · [Cost Report](08-cost-report.md) · [Decision records](adr/README.md) |

---

## 1. What is delivered

- **The application**: six services and a web frontend (user, catalog, booking, payment, notification, frontend),
  plus the data generator and the daily data export. The app stays minimal: payment is a mock and e-tickets are
  written to the log in PROD (BRD §3, out of scope).
- **The platform**: DEV on a Vagrant VM on the laptop and PROD on AWS, both k3s and both built from code; one
  Jenkins job that tests, scans, builds and promotes the same image from DEV to PROD with one approval; canary
  releases with automatic roll back; Prometheus, Alertmanager, SLOs and CloudWatch watchdog alarms; logs in
  CloudWatch Logs; daily backups to S3 with a tested restore; network policies and Pod Security `restricted`; a
  daily data pipeline to Databricks with a dashboard.
- **The documents** listed above. Every decision record is Accepted or Superseded.

## 2. What runs in PROD

### 2.1 Our images

Every image is in ECR `072262450408.dkr.ecr.us-east-1.amazonaws.com/trainee-30246-matinee-ecr-<component>`; the
tag is the 7-character SHA of the commit it was built from. The tags are set in
`deploy/apps/<component>/overlays/prod/kustomization.yaml`; ECR tags are immutable.

| Component | Runs as | Pods | Tag | Built from |
|---|---|---|---|---|
| user-svc | Rollout | 1 | `25f6afe` | 18 Dec 2026: base-image security fixes in every image |
| catalog-svc | Rollout (+ seed Job) | 2 | `25f6afe` | same |
| booking-svc | Rollout | 2 | `4d42bf1` | 23 Dec 2026: outbox relay locks its batch; seat map answers 503 when a store is down (ADR-073) |
| payment-svc | Rollout | 1 | `25f6afe` | 18 Dec 2026 |
| notification-svc | Rollout | 1 | `25f6afe` | 18 Dec 2026 |
| frontend | Rollout | 1 | `25f6afe` | 18 Dec 2026 |
| data-generator | CronJob, every 30 min 09:00–17:30 on working days | — | `25f6afe` | 18 Dec 2026 |
| data-export | CronJob, 18:00 on working days | — | `25f6afe` | 18 Dec 2026 |

Checked in PROD on 24 Dec 2026, 13:14 Dhaka: the running pods use exactly these tags (the extra pods are finished
CronJob and seed Job runs), and all 19 Argo CD Applications are Synced and Healthy. To check it again, PROD shell (`06-runbook.md` §1.2):

```bash
k -n matinee get pods -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[0].image' | sed 's#.*/trainee-30246-matinee-ecr-##'
k -n argocd get applications
```

### 2.2 Platform and tool versions

The same as `04-technical-specification.md` §15, frozen here. Every version is pinned in the file that installs it.

| Area | Versions |
|---|---|
| Runtimes | Go 1.27.5 · Node.js 24.23.0 · Python 3.14.11 |
| Data stores | PostgreSQL 18.7 · MongoDB 8.0.38 · Redis 8.12.0 · RabbitMQ 4.4.1 |
| Kubernetes | k3s v1.37.3+k3s1 · Traefik 3.7.19 (bundled) · Gateway API CRDs v1.6.3, standard channel |
| Delivery | Argo CD v3.6.4 (chart 10.20.6) · Argo Rollouts v1.10.2 · Gateway API plugin v0.18.0 · Jenkins 2.580.3 (DEV VM) |
| Secrets | External Secrets Operator chart 2.15.0 (PROD) · Sealed Secrets chart 2.22.0, controller 0.41.2 (DEV) |
| Observability | `prometheus` chart 31.3.1 (Prometheus v3.17.0, Alertmanager v0.35.1, kube-state-metrics 2.21.0, node-exporter 1.13.1) · Sloth v0.16.0 · Fluent Bit chart 0.59.0 (5.2.1) · Grafana 13.3.3 (laptop) · Mailpit v1.34.1 (DEV) |
| Security checks | gitleaks v8.30.1 · Semgrep 1.189.0 · Trivy 0.77.0 |
| Infrastructure | Terraform 1.16 · AWS provider 6.75.0 · AWS CLI 2.43.6 on the server · ECR credential provider v1.37.1 · Vagrant box bento/ubuntu-24.04 202510.26.0 |

### 2.3 AWS resources

Everything is made by Terraform (`infra/terraform/state-bootstrap` and `infra/terraform/prod`); nothing was made in
the console except the CI user's access key, which is kept out of the Terraform state on purpose. Each resource
is named `trainee-30246-matinee-<type>-<role>` and carries the 5 tags. Main resources: one VPC with one public
subnet and an S3 gateway endpoint (no NAT gateway, Elastic IP or load balancer); the server
`trainee-30246-matinee-ec2-app-01` with a 20 GB root and a 10 GB data volume (gp3); 8 ECR repositories; 3 S3
buckets (Terraform state, raw data, backups, 14-day lifecycle on backups); 13 SSM parameters (SecureString); 7 log
groups (7 days); the SNS alert topic; 2 CloudWatch watchdog alarms; the start and stop schedules; 3 IAM roles and
the CI user, each with the trainee boundary. Full list: `04-technical-specification.md` §5, cost per item:
`08-cost-report.md` §1.

## 3. Measured results

### 3.1 Service level

| SLO (booking API, operating hours) | Target | Measured at the freeze |
|---|---|---|
| Availability: requests answered without a 5xx | ≥ 99.5 % | 99.89 % (error budget left 78.8 %) |
| Latency: requests faster than 500 ms | ≥ 95 % | 100.00 % (error budget left 100 %) |

Measured from booking-svc's own metrics by the Sloth rules, read on the Grafana *SLO* dashboard on 24 Dec 2026, 13:23 Dhaka
(or the queries in `06-runbook.md` §8.1). The burn rate was 0 for both and no burn-rate alert was firing. Prometheus started empty after the full rebuild on 22 Dec, so the figures cover 22–24 Dec
(three working days), not a full 7-day window; see §5.

Requests in that window (22 Dec to 24 Dec, 13:23 Dhaka): about 1,257 on the booking API (`/api/booking/*`), 4 of them answered with a 5xx.
By plain count that is 99.68 %; the Sloth figure above averages the short-window ratios over time, so it differs a little. Both are above the target.

**Limit:** the figures come from booking-svc's own metrics. Requests that fail while booking-svc or the server is down
(no answer, or a 502/503 from Traefik) are not counted, so users can see more errors than these figures show.

### 3.2 Recovery

| Target (BRD) | Measured | Met |
|---|---|---|
| RTO ≤ 30 min for a full rebuild | about 15 min (at most 15 min 21 s) from `terraform destroy` to every application Healthy with the data restored | yes |
| RPO ≤ 24 h | daily backup at 18:30 on working days, kept 14 days; 0 rows lost against the backup in both restore drills | yes |
| One database restored | 36 s for the restore Job (2 min 27 s outage with the operator) | — |
| Failures do not lose bookings | no booking lost in any failure test: app pod, PostgreSQL, RabbitMQ, notification-svc stopped, server reboot (105 s), bad release (rolled back in about 90 s) | yes |

Details and the plan per scenario: `07-recovery.md` §2 and §3.

### 3.3 Releases and security

| Check | Result |
|---|---|
| A change reaches PROD | through the pipeline only: tests, Semgrep, gitleaks, Trivy, the same image promoted from DEV to PROD with one approval (`06-runbook.md` §4.1) |
| A bad release | the canary's Prometheus check fails and Argo Rollouts goes back to the previous version while the app stays up |
| Images | every PROD image passed the pipeline's Trivy check: no fixable HIGH or CRITICAL finding (a finding fails the build) |
| Secrets | none in Git or in images: gitleaks over the whole history finds no leak; PROD secrets come from SSM Parameter Store |
| Exposure | only ports 80 and 443 are public; Kubernetes API, Argo CD and Prometheus are reached through SSM only; NetworkPolicies and Pod Security `restricted` in `matinee` and `data` |
| Access | 3 IAM roles and the CI user, each with the boundary and one least-privilege inline policy; no SSH; IMDSv2 |

### 3.4 Cost

| | USD |
|---|---|
| Cost so far, 1–23 Dec 2026 (Cost Explorer, tag `Owner = trainee-30246`) | 4.94 |
| The same with the public IPv4 address, which carries no tag | about 5.39 |
| Whole project, to the destroy at handover | about 7.3 |
| Per month on the working-day schedule (220 h) | about 13 (BRD estimate 13–16) |
| Per month if the server ran all the time | about 37 |

Details and the destroy steps: `08-cost-report.md`.

## 4. Must-haves at the freeze

Each must-have of the BRD (§5), where it is proven, and the re-check in DEV, PROD and AWS on 24 Dec 2026,
15:39–15:56 Dhaka. Every must-have passed.

| ID | Must-have | Proven by | Re-check at the freeze |
|---|---|---|---|
| BR-1 | A live system and a test copy | DEV (VM) and PROD (AWS) run the same images; §2.1 | passed: a booking made and confirmed in PROD; DEV runs the same 8 tags; all 19 PROD Applications Synced and Healthy |
| BR-2 | Nothing built by hand | full rebuild from code in about 15 min (§3.2); `vagrant destroy/up` for DEV | passed: `terraform plan` showed only the two watchdog alarm descriptions; applied (0 added, 2 changed, 0 destroyed), so AWS matches the code |
| BR-3 | Containers on Kubernetes | every service and data store runs as pods on k3s in both environments | passed: node Ready, 30 pods Running, 6 rollouts and 4 StatefulSets fully available |
| BR-4 | Safe, automatic releases | §3.3: pipeline with one approval, automatic roll back of a bad release | passed: the last pipeline runs are green; every rollout runs its desired pods with the tags promoted through DEV |
| BR-5 | We know before customers do | dashboard per service, alert emails, SLO measured (§3.1), watchdog alarms | passed: 14 of 14 Prometheus targets up, no pod restart in the last hour, both watchdog alarms OK, SNS email subscription confirmed, both SLOs met (§3.1) |
| BR-6 | Data safe, failures not scary | restore drills, failure tests, RTO and RPO (§3.2, `07-recovery.md`) | passed: backup CronJob active, last backup 23 Dec 18:30 in S3, restore CronJob suspended and ready |
| BR-7 | Secure | §3.3 | passed: the security group allows only 80 and 443; NetworkPolicies in `matinee` (13) and `data` (8); Pod Security `restricted` on both |
| BR-8 | Business data works for us | daily export at 18:00, checks with failure email, re-run and backfill without duplicates, silver and gold rebuilt from raw, dashboard (`06-runbook.md` §9) | passed: data export Complete on 22 and 23 Dec; the Databricks runs of 22 and 23 Dec 18:00 succeeded |
| BR-9 | Bill under control | §3.4; server stopped outside working hours | passed: start and stop schedules enabled |
| BR-10 | Run it without us | the documents in the table at the top | passed: every document in `docs/`, 75 of 75 decision records Accepted, no secret in the repository |

## 5. Known issues and limits

| Issue | Effect | What to do |
|---|---|---|
| One server, one zone (the AWS rules allow one server) | a server failure is a full outage: about 2 min for a reboot, about 15 min for a rebuild | the watchdog alarms recover or reboot the server (`06-runbook.md` §7.13, §7.14); rebuild: `07-recovery.md` §2.1 |
| Memory is tight: about 1 GiB available and about 0.7 GiB swap in use | no room for more replicas or new components; no autoscaling (HPA): the node is fixed and metrics-server is kept only for `kubectl top` | `NodeMemoryHigh` and `ContainerMemoryNearLimit` alerts (`06-runbook.md` §7.8, §7.9) |
| No Elastic IP and no domain | the address changes at every start; the certificate is self-signed, so browsers warn once | `06-runbook.md` §3 |
| The site is open to the whole internet (ports 80 and 443) | needed, because it is a public booking site; what protects it: only 80 and 443 are open in the security group, HTTP goes to HTTPS, no SSH (SSM only), the admin UIs are reached only through SSM port forwarding, and NetworkPolicies let each app pod reach only what it needs. There is no rate limit or WAF | add a rate limit at Traefik and a WAF in front if the site gets real traffic |
| A bad release reaches some users before the canary stops it | about one in five requests can fail for about 90 seconds (103 × 503 on 17 Dec, 94 × 503 in 87 s on 21 Dec) | start the canary at 5 % of the traffic to make this smaller |
| One backup a day (18:30 on working days) | if the disk is lost before the evening backup, the paid bookings of that day are lost; inside the 24-hour target | for a real cinema: a backup every hour, or continuous WAL archiving of PostgreSQL to S3 |
| Server off outside 09:00–19:00 on working days | the app is not reachable at night, at weekends and on holidays, by design | start by hand: `06-runbook.md` §2.2 |
| Mock payment, e-tickets only in the log in PROD | no real money and no real email to customers (out of scope in the BRD) | — |
| The SLO window started again on 22 Dec (rebuild drill) | the SLO figures in §3.1 cover three working days, not 7 days; every rebuild empties Prometheus | read the *SLO* dashboard again after a full week of operation |
| Grafana runs on the engineer's laptop | dashboards are not available when the laptop is off; alerts and canary checks still work, because Prometheus and Alertmanager run in the cluster | `06-runbook.md` §6.1 |
| Third-party namespaces (`argo-rollouts`, `kube-system`, `monitoring`, `platform`) have no NetworkPolicies of ours | a compromised pod there could use the server's role through the metadata service; nothing in them is reachable from outside (accepted risk, ADR-075) | — |
| ECR's scan on push scans nothing (account setting) | no automatic scan in the registry | Trivy in the pipeline scans every image before it is pushed |
| No scheduled volume snapshots (the boundary does not allow them) | recovery uses the daily dumps, so up to one working day of data can be lost; Redis holds (5 min) and messages in flight are not backed up | `07-recovery.md` §1 |
| No copy outside `us-east-1` | loss of the region or the account is not covered | — |
| Secret rotation (`06-runbook.md` §8.2) has not been rehearsed in PROD | the steps are written but not proven | rehearse in DEV first |
| A data-generator run can fail when it starts with the server at 09:00 or while a store is down | the run is lost (it only makes test bookings); the next run 30 min later works. Failed Job pods stay listed in Error (in PROD at the freeze: two data-generator runs, the first try of the RabbitMQ definitions import, which then succeeded, and one failure-test Job); in DEV the `data-generator` Application shows Degraded until a later run succeeds | nothing; `k -n matinee delete job <name>` removes a failed Job |
| Dependency notices with no effect in PROD | pika 1.5.0 marks `BlockingConnection` deprecated (pinned, works); `prom-client` is kept although npm points to a new package; the local compose stack uses Traefik v3.8.0, k3s 3.7.19 | review when the next version of each is needed |

## 6. After the freeze

- No change to the repository or to PROD. A fix found after the freeze is recorded here as a known issue, not
  deployed.
- The server keeps its schedule (09:00–19:00 on working days, no start on Fri 25 Dec) until the handover.
- At handover the platform is shown live and destroyed: `08-cost-report.md` §5.

## 7. Sign-off

| Role | Name | Date |
|---|---|---|
| Delivered by (contractor) | Fahim Ahmed | 24 Dec 2026 |
| Accepted by (client, engineering lead) | | |

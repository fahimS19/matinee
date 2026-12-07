# Matinee — Business Requirements Document (BRD)

| | |
|---|---|
| Project | Matinee: cinema booking product made production-ready |
| Client | The Matinee start-up (represented by the engineering lead) |
| Contractor | Fahim Ahmed, DevOps engineer (trainee `30246`) |
| Engagement | 1–29 December 2026, 19 working days |
| Version | 1.1, Mon 7 Dec 2026: schedule dates only (final freeze 24 Dec, presentation 28/29 Dec). v1.0: Checkpoint 1, Fri 4 Dec |
| Related | [Project Plan](03-project-plan.md) · [WBS](02-wbs.md) · [Technical Specification v1](04-technical-specification.md) · [Redmine plan](redmine-plan.md) |

---

## 1. Background

Matinee lets customers browse movies and shows, pick seats, pay and receive an e-ticket by email. The developers built it as six small services that run only on a laptop.

| Today the client has… | …and this is what it costs them |
|---|---|
| No servers and no environments | Nobody outside the office can book a ticket |
| Manual builds and deployments | Every release is slow, risky and depends on one person |
| No monitoring or alerts | Customers find the problems first |
| No backups and no recovery plan | One bad day could lose every booking |
| No documentation | Nobody else can run or fix the system |

## 2. Business goals

1. Customers can book tickets online, on a live system, while changes are tried on a test copy first.
2. New versions go live often and without fear: checked automatically and undone automatically if they misbehave.
3. The team learns about a problem before customers do.
4. Booking data is never lost, and the team knows how long a recovery takes.
5. Every morning the business can read yesterday's sales and seat occupancy in a report it trusts.
6. The platform is secure and its monthly bill is known and small.
7. Another engineer can run, fix and rebuild the platform from the documents alone.

## 3. Scope

**In scope**

- The existing application: frontend, user, catalog, booking, payment (mock) and notification services, with PostgreSQL, MongoDB, Redis and RabbitMQ.
- A DEV environment on a virtual machine on the engineer's laptop and a PROD environment on AWS, both built from code.
- Automated build, test, security checks and release to DEV and PROD, with approval and rollback.
- Monitoring, alerts and a measured service level.
- Backups, restore, failure tests and a recovery plan.
- A daily data flow from the application to a business report in Databricks.
- Cost tracking, handover documents, final presentation and clean-up of AWS.

**Out of scope**

- New application features (they earn no marks; the app stays minimal).
- Real payments: payment-svc is a mock that approves every card except one test card.
- Real email delivery in PROD (e-tickets are logged; DEV uses Mailpit).
- Paid third-party services, domains or certificates (a self-signed certificate is used).
- High availability across servers or zones: the AWS rules allow one server.

## 4. Stakeholders

| Role | Who | Interest |
|---|---|---|
| Client / engineering lead | Trainer | Approves the plan and each checkpoint, reviews Redmine, signs off at handover |
| DevOps engineer (contractor) | Fahim Ahmed | Plans, builds, operates, documents and presents everything |
| Customers | Public (simulated by the data generator) | Book tickets reliably and quickly |
| Business owner | Client | Reads the daily sales report, watches the cost |
| Future operator | Another engineer | Runs and rebuilds the platform from the documents |

## 5. Business requirements (the 10 must-haves)

| ID | Requirement | Accepted when | Proven at |
|---|---|---|---|
| BR-1 | **A live system and a test copy.** PROD runs on AWS; DEV runs on a VM on the laptop, and changes are tried there first | The app works end to end in DEV (VM) and in PROD (AWS), same images | Checkpoint 2 (11 Dec) |
| BR-2 | **Nothing built by hand.** Every environment can be destroyed and rebuilt from code | `vagrant destroy/up` and `terraform destroy/apply` each return a working platform; no console-made resource | Checkpoint 2 |
| BR-3 | **Containers on Kubernetes.** Every service runs in containers on Kubernetes in DEV and PROD | All services and data stores run as pods on k3s in both environments | Checkpoint 2 |
| BR-4 | **Safe, automatic releases.** A change reaches PROD tested, security-checked and as the same build that passed DEV, with only an approval step; a bad release rolls back without downtime | One commit travels to PROD through the pipeline; a deliberately bad release is rolled back automatically while the app stays up | Checkpoint 3 (18 Dec) |
| BR-5 | **We know before customers do.** Health of every service visible, alert on breakage, an agreed and measured service level | Dashboards per service; a broken service sends an alert email; SLO (99.5 % non-5xx, 95 % < 500 ms on the booking API) measured | Checkpoint 3 |
| BR-6 | **Data safe, failures not scary.** Backups taken, restore proven, parts broken on purpose, recovery time and data loss stated | Restore drill and full rebuild timed; failure tests recorded; RTO and RPO written down | Checkpoint 4 (24 Dec) |
| BR-7 | **Secure.** No secrets in code or images, least access, nothing public that need not be | Only ports 80/443 public; secrets from Parameter Store / Sealed Secrets; scans clean; per-service logins and network policies | Checkpoint 4 |
| BR-8 | **Business data works for us.** Daily automatic collection, cleaning and report; told when it fails; safe re-runs; raw data kept | Several days of automatic runs; dashboard; failure email; re-run gives the same numbers; report rebuilt from raw | Checkpoint 4 |
| BR-9 | **Bill under control.** Cost known now and per month, kept low | Cost report from Cost Explorer; server stopped outside working hours | Checkpoint 4 |
| BR-10 | **Run it without us.** Documents let another engineer operate, fix and rebuild | Runbook, recovery plan, cost report, final technical specification and decision records delivered | Checkpoint 4 |

## 6. Constraints

| Area | Constraint |
|---|---|
| Time | 19 working days; checkpoints 4, 11, 18, 24 Dec; final freeze 24 Dec, 17:00 (same day as Checkpoint 4); presentation Mon 28 or Tue 29 Dec, with the clean-up proof and reflection the same day; no work 16 and 25 Dec |
| AWS | One region; one `t3a.medium` server; gp3 storage up to 30 GB; no NAT gateway, Elastic IP or load balancer; names start with `trainee-30246-`; 5 tags on every resource; IAM roles need the trainee boundary; everything from code |
| Budget | Only the assigned AWS access; no paid third-party services, domains or certificates |
| Data | Databricks Free Edition (push only, daily quota) |
| Team | One engineer; other trainees are competitors (nothing shared) |
| Hours | Server runs only in working hours (09:00–19:00 Asia/Dhaka, Mon–Fri) |

## 7. Assumptions

- The engineering lead answers open questions (second EBS volume, VPC CIDR) within the first two weeks.
- No real customers: a data generator creates realistic daily bookings through the public API.
- The laptop (16 GB RAM) can run a 4 vCPU / 7 GiB VM next to Windows (checked on the first DEV day; 10 GiB left Windows too little, ADR-046).
- Reports show business numbers only (no names, emails or card numbers).

## 8. Success measures

| Measure | Target |
|---|---|
| Booking API availability | ≥ 99.5 % non-5xx in operating hours (7-day window) |
| Booking API latency | 95 % of requests < 500 ms |
| Recovery point (RPO) | ≤ 24 h |
| Recovery time (RTO), full rebuild | ≤ 30 min |
| Release lead time, commit → PROD | Same day, one approval click |
| AWS cost | ≈ 13–16 USD per month |

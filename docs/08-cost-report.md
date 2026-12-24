# Matinee — Cost Report

What the platform costs so far and per month, how the cost is kept low, and how everything is removed at handover
so that nothing is billed afterwards. Design: `ARCHITECTURE.md` §9 and §10. Written with #661196 on 24 Dec 2026.

Only PROD costs money. DEV (Vagrant VM with Jenkins), Grafana (engineer's laptop, ADR-044), GitHub and Databricks
Free Edition cost nothing.

| | USD |
|---|---|
| Cost so far, 1–23 Dec 2026 (Cost Explorer, tag `Owner = trainee-30246`, §2) | 4.94 |
| The same with the public IPv4 address, which carries no tag (§2.3) | about 5.39 |
| Whole project, to the destroy at handover (§2.4) | about 7.3 |
| Per month on the working-day schedule (§3) | about 13 |
| Per month if the server ran all the time (§3) | about 37 |

Prices are AWS on-demand list prices for `us-east-1` (Linux), the same as in `ARCHITECTURE.md` §10. Every measured
cost in §2 equals its usage × the list price below.

## 1. What is billed

| Resource | Terraform | How it is billed | Price |
|---|---|---|---|
| Server `trainee-30246-matinee-ec2-app-01`, `t3a.medium` | `prod/compute.tf` | per running hour; nothing while stopped | $0.0376 / h |
| CPU above the 20 % baseline (`unlimited` credits, ADR-054) | `prod/compute.tf` | per vCPU-hour above the baseline | $0.05 / vCPU-h |
| Root volume 20 GB + data volume 10 GB, gp3 | `prod/compute.tf` | per GB-month, also while the server is stopped | $0.08 / GB-month |
| Public IPv4 address (auto-assigned) | `prod/network.tf` | per hour while the server runs; released when it stops | $0.005 / h |
| 8 ECR repositories `-ecr-*` | `prod/ecr.tf` | image storage | $0.10 / GB-month |
| 3 S3 buckets (state, data-raw, backup) | `state-bootstrap/` | storage and requests | $0.023 / GB-month |
| 7 log groups `/trainee-30246/matinee/*`, 7-day retention | `prod/logs.tf` | log data stored (the data sent in is free up to 5 GB a month) | $0.03 / GB-month |
| 2 CloudWatch alarms (watchdog, ADR-064) | `prod/watchdog.tf` | free up to 10 alarms | — |

Free at this size: VPC, subnet, internet gateway, the S3 gateway endpoint, security group, IAM roles and the CI
user, SSM Parameter Store (standard parameters) and Session Manager, the `aws/ebs` and `aws/ssm` keys, SNS email
(1,000 a month free), EventBridge Scheduler (14 million calls a month free), data out to the internet (first
100 GB a month free).

## 2. Cost so far

Read with the Cost Explorer API on 24 Dec 2026, 1–23 Dec (the end date is not included, and today's data is not
complete yet), unblended cost, filter tag `Owner = trainee-30246`. PROD was first created on 9 Dec (#661149), so
the figures cover 15 days, 9–23 Dec. Laptop (Git Bash); each API call costs $0.01:

```bash
aws ce get-cost-and-usage --region us-east-1 \
  --time-period Start=2026-12-01,End=2026-12-24 \
  --granularity MONTHLY --metrics UnblendedCost \
  --filter '{"Tags":{"Key":"Owner","Values":["trainee-30246"]}}' \
  --group-by Type=DIMENSION,Key=SERVICE \
  --query 'ResultsByTime[].Groups[].[Keys[0],Metrics.UnblendedCost.Amount]' --output table
```

- Total: the same call without `--group-by` and with `--query 'ResultsByTime[].Total.UnblendedCost'`.
- By usage type (§2.2): `--metrics UnblendedCost UsageQuantity`, `--group-by Type=DIMENSION,Key=USAGE_TYPE` and
  `--query 'ResultsByTime[].Groups[].[Keys[0],Metrics.UsageQuantity.Amount,Metrics.UnblendedCost.Amount]'`.

Screenshots: `661196-01-cost-by-service.png`, `661196-02-cost-total.png` (4.9355 USD),
`661196-03-cost-by-usage-type.png`.

### 2.1 By service

| Service (as Cost Explorer names it) | USD, 1–23 Dec | Share |
|---|---|---|
| Amazon Elastic Compute Cloud - Compute | 3.38 | 69 % |
| EC2 - Other | 1.54 | 31 % |
| Amazon EC2 Container Registry (ECR) | 0.014 | < 1 % |
| Amazon Simple Storage Service (S3) | 0.0015 | < 1 % |
| AmazonCloudWatch | 0.0007 | < 1 % |
| Amazon Simple Notification Service | 0 | |
| CloudWatch Events (EventBridge Scheduler) | 0 | |
| **Total** | **4.94** | |

### 2.2 By usage type

| Usage type | Used | USD | What it is |
|---|---|---|---|
| `BoxUsage:t3a.medium` | 89.96 h | 3.3826 | the server's running hours |
| `CPUCredits:t3a` | 9.23 vCPU-h | 0.4614 | CPU above the baseline (EC2 - Other) |
| `EBS:VolumeUsage.gp3` | 13.42 GB-month | 1.0735 | the two volumes (EC2 - Other) |
| `DataTransfer-Regional-Bytes` | 0.27 GB | 0.0024 | traffic inside the region (EC2 - Other) |
| `TimedStorage-ByteHrs` | 0.14 GB-month | 0.0136 | ECR images |
| `Requests-Tier1`, `Requests-Tier2` and others | 297 + 636 requests | 0.0015 | S3 uploads and reads |
| `USE1-TimedStorage-ByteHrs` | 0.02 GB-month | 0.0007 | CloudWatch log storage |
| `USE1-DataProcessing-Bytes` | 0.40 GB | 0 | log data sent to CloudWatch (free tier) |
| `DataTransfer-Out-Bytes` | 0.58 GB | 0 | traffic to the internet (free tier) |
| `DeliveryAttempts-SMTP` | 33 | 0 | alert emails through SNS |
| `USE1-ScheduledInvocation` | 17 | 0 | scheduler start and stop calls |
| Small transfers to other regions (`USE1-*-AWS-In/Out-Bytes`, CloudFront) | < 0.01 GB | < 0.0001 | AWS service traffic |

EC2 - Other is the CPU credits, the volumes and the regional traffic: 0.4614 + 1.0735 + 0.0024 = 1.5373.

### 2.3 What the figures show

- The server is the cost: running hours, CPU credits and volumes are 4.92 of the 4.94 USD. It ran **89.96 h** in
  15 days, against 360 h if it had run all the time: the schedule works.
- CPU: 9.23 vCPU-h above the baseline in 90 h is about 0.10 vCPU-h an hour. The baseline is 2 vCPU × 20 % =
  0.40 vCPU-h an hour, so the server averages about 25 % CPU and pays about $0.005 an hour extra (ADR-054).
- The volumes are billed every day, also when the server is stopped (weekends, 16 Dec): 30 GB × $0.08 = $2.40 a
  month.
- ECR, S3 and CloudWatch together are 0.016 USD: images (0.14 GB-month), backups, CSV exports, logs and alarms cost
  almost nothing at this size. SNS (33 emails) and EventBridge (17 calls) cost 0.
- The public IPv4 address is not in the list: its charge carries no `Owner` tag, so the filter does not see it.
  89.96 h × $0.005 = **about $0.45**, so the real cost so far is about 5.39 USD.
- No credit lines appear under the filter, so 4.94 USD is the usage cost.

### 2.4 To the end of the project

The server still runs on Thu 24 Dec and Mon 28 Dec, and on Tue 29 Dec if the presentation is that day: at most
about 30 h. The volumes are billed for at most 6 more days. The rows below take the longest case.

| Item | USD |
|---|---|
| Cost so far with the public IPv4 address (§2.3) | 5.39 |
| 30 h × ($0.0376 server + $0.005 IPv4 + $0.005 CPU credits) | 1.43 |
| Volumes: 30 GB × $0.08 × 6 / 31 days | 0.46 |
| ECR, S3, CloudWatch for 6 days | < 0.01 |
| **Whole project** | **about 7.3** |

After the destroy (§5) nothing is left that can be billed.

## 3. Cost per month

The schedule runs the server 09:00–19:00 on working days: about 22 days × 10 h = **220 h** a month. A month has
730 h. The per-hour rates are the measured ones from §2.

| Item | Working-day schedule, 220 h | Always on, 730 h |
|---|---|---|
| Server (× $0.0376) | 8.27 | 27.45 |
| CPU credits (× about 0.10 vCPU-h × $0.05) | 1.13 | 3.75 |
| Public IPv4 (× $0.005) | 1.10 | 3.65 |
| Volumes, 30 GB gp3 (all month) | 2.40 | 2.40 |
| ECR, S3, CloudWatch, SNS, EventBridge, traffic | < 0.05 | < 0.05 |
| **Total per month** | **about 13** | **about 37** |

The earlier estimate (`ARCHITECTURE.md` §10, BRD) was 13–16 USD a month; the measured rate is at its lower end.
The CPU credits are higher than estimated (the server averages about 25 %, not 22 %), but ECR, S3 and CloudWatch
cost cents, not the 1–2 USD that was planned for them.

The log data sent to CloudWatch (0.40 GB since 16 Dec, about 1.5 GB a month) and the traffic to the internet stay
inside the free tier. Without it the logs would add about $0.75 a month.

## 4. How the cost is kept low

| Choice | Saves per month (list price) | Decision |
|---|---|---|
| Server stopped 19:00–09:00, at weekends and on holidays (EventBridge Scheduler) | about 24 (server, CPU credits and IPv4: 730 h → 220 h) | ADR-024, ADR-056, ADR-069 |
| No NAT gateway: one public subnet, admin through SSM, S3 gateway endpoint for S3 and ECR layers | about 33 (+ $0.045 per GB through it) | ADR-014 |
| No load balancer: Traefik takes 80/443 on the server itself (k3s ServiceLB) | about 22 (ALB $0.0225/h + at least one LCU) | `ARCHITECTURE.md` §3 |
| No Elastic IP: the public IP is auto-assigned and released when the server stops | about 2.5 (an Elastic IP is billed every hour, also while stopped) | `ARCHITECTURE.md` §3 |
| gp3 instead of gp2, 30 GB in total (20 root + 10 data), the academy maximum | 0.60 against gp2 | ADR-050 |
| One `t3a.medium` for the whole PROD platform; memory budget per component | a second server would cost the same again | `ARCHITECTURE.md` §9 |
| Prometheus, Alertmanager and Fluent Bit in the cluster; Grafana on the laptop; EC2 detailed monitoring off | about 2.10 (detailed monitoring), and no paid CloudWatch metrics or dashboards | ADR-044, ADR-059, ADR-060 |
| Logs kept 7 days in CloudWatch, backups 14 days in S3 (lifecycle rule) | storage stays small (measured: less than 0.01 USD) | ADR-059, ADR-070 |
| DEV, Jenkins and Grafana on the laptop; Databricks Free Edition | no AWS cost at all | ADR-010, ADR-025 |

Without the schedule the platform would cost about 37 USD a month instead of about 13: the schedule alone cuts the
bill by about 65 %. A NAT gateway or a load balancer, which the design avoids, would each have cost more than the
whole platform does now.

What could still raise the cost:

- CPU credits: a CPU-heavy workload in `unlimited` mode is billed above the baseline. Watched with the metric
  `CPUSurplusCreditsCharged` (ADR-054); today it is about $0.005 an hour.
- A server started by hand at the weekend runs until the next 19:00 stop on a working day, up to about 58 h
  (about $2.80). The stop schedule runs Monday to Friday, so it always stops the server on the next working day.
- ECR keeps every image (no lifecycle policy). It cost 0.014 USD so far; a lifecycle policy (keep the last 10
  tags per repository) would cap it if the project ran for longer.

Cost is checked in Cost Explorer twice a week with the filter `Owner = trainee-30246`.

## 5. Destroy at handover

On the presentation day (#661206, 28 or 29 Dec) everything in AWS is destroyed, and #661207 proves that nothing
billable is left. The demo data is not kept. All commands run on the laptop (PowerShell, the engineer's AWS CLI).

### 5.1 What Terraform destroys

`terraform destroy` in `infra/terraform/prod` removes the whole PROD stack: the server and its public IP, both
volumes, the VPC with its subnet, internet gateway, route table, S3 endpoint and security group, the IAM roles and
instance profile, the CI user and its policy, the SSM parameters, the 7 log groups, the SNS topic and its email
subscription, the start and stop schedules and their group, and the two watchdog alarms.

### 5.2 What Terraform cannot destroy, why, and what to do

| Item | Why Terraform cannot remove it | What to do |
|---|---|---|
| Images in the 8 ECR repositories | The repositories are made without `force_delete`, so Terraform asks AWS to delete them as they are, and AWS refuses to delete a repository that still holds images. The destroy would stop there. Adding `force_delete` now would be a change after the freeze. | Before the destroy, delete each repository with its images (`--force`). Terraform then finds them gone and skips them. |
| The CI user's access key | Made by hand with `aws iam create-access-key` on purpose: as a Terraform resource its secret would be stored in the state (`ci-user.tf`). Terraform does not know it, and AWS refuses to delete a user that still has a key. | Before the destroy, delete the key. |
| The 3 buckets of `state-bootstrap`: `-s3-iac-state`, `-s3-data-raw`, `-s3-backup` | `prevent_destroy` on purpose, so that a PROD destroy or rebuild never loses the Terraform state, the raw exports or the backups (`07-recovery.md` §2.1). `-s3-iac-state` holds the PROD state, so it must live until the PROD destroy is over. The two versioned buckets also keep old versions of every file. | After the PROD destroy, empty each bucket in the S3 console (Empty also removes the old versions) and delete it with the CLI. `terraform destroy` in `state-bootstrap` then only clears its local state. |

Not in AWS and not billed, closed the same day: the GitHub deploy key used by Argo CD, the Databricks token, and the
DEV VM (`vagrant destroy -f`).

### 5.3 Steps

1. Delete the ECR repositories with their images:

   ```powershell
   $repos = "frontend", "user-svc", "catalog-svc", "booking-svc", "payment-svc", "notification-svc", "data-export", "data-generator"
   foreach ($r in $repos) { aws ecr delete-repository --repository-name "trainee-30246-matinee-ecr-$r" --force --region us-east-1 }
   ```

2. Delete the CI user's access key:

   ```powershell
   aws iam list-access-keys --user-name trainee-30246-matinee-user-ci --query "AccessKeyMetadata[].AccessKeyId" --output text
   ```
   ```powershell
   aws iam delete-access-key --user-name trainee-30246-matinee-user-ci --access-key-id <id from the line above>
   ```

3. Destroy PROD, in `infra/terraform/prod` (the plan lists every resource before `yes`):

   ```powershell
   terraform destroy
   ```

   Fluent Bit cannot make a log group again while the server shuts down (`auto_create_group Off`).

4. Remove the buckets, the state bucket last. For `trainee-30246-matinee-s3-backup`,
   `trainee-30246-matinee-s3-data-raw` and then `trainee-30246-matinee-s3-iac-state`: S3 console → the bucket →
   Empty, then:

   ```powershell
   aws s3 rb s3://<bucket name>
   ```

   Then, in `infra/terraform/state-bootstrap`:

   ```powershell
   terraform destroy
   ```

### 5.4 Check that nothing is left

Proof for #661207. Each command should print an empty list:

```powershell
aws resourcegroupstaggingapi get-resources --tag-filters Key=Owner,Values=trainee-30246 --region us-east-1 --query "ResourceTagMappingList[].ResourceARN"
```
```powershell
aws ec2 describe-volumes --filters Name=tag:Owner,Values=trainee-30246 --region us-east-1 --query "Volumes[].VolumeId"
```
```powershell
aws ec2 describe-snapshots --owner-ids self --filters Name=tag:Owner,Values=trainee-30246 --region us-east-1 --query "Snapshots[].SnapshotId"
```
```powershell
aws iam list-roles --query "Roles[?starts_with(RoleName, 'trainee-30246-matinee')].RoleName"
```
```powershell
aws s3 ls | Select-String "trainee-30246-matinee"
```

The tagging API can list a deleted resource for a short time; run it again later if one shows up. In Cost Explorer
the daily cost goes to 0 from the day after the destroy.

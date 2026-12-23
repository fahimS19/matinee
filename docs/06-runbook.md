# Matinee — Operations Runbook

How to run the platform day to day: the exact steps, so that another engineer can operate it without the author.
Design and decisions: `ARCHITECTURE.md`, `adr/`. When something breaks badly (a lost database, a lost server):
`07-recovery.md`.

Sections 1–8 are written with #661197, section 9 with #661194, section 10 with #661188, section 11 with #664523.
Every alert rule links to its entry in section 7 (annotation `runbook_url`, shown in the alert email).

Where commands run:

| Name | What it is |
|---|---|
| *laptop* | PowerShell on the engineer's laptop with the engineer's AWS CLI profile, in the repo root |
| *WSL* | A WSL Ubuntu terminal (Grafana and its port forward, §6) |
| *PROD shell* | `aws ssm start-session --target <instance-id> --region us-east-1`, then `bash` and `alias k='sudo k3s kubectl'` (§1) |
| *DEV VM shell* | `cd infra\dev-vm; vagrant ssh`, then `alias k='sudo k3s kubectl'` |

## 1. Access

PROD has no SSH and no open admin port: the security group lets in only 80 and 443 (ADR-014, ADR-030). Everything
goes through AWS Systems Manager as the engineer's IAM user.

### 1.1 Find the server

The instance ID changes after a rebuild; look it up by its name tag (laptop):

```powershell
$id = aws ec2 describe-instances --region us-east-1 --filters "Name=tag:Name,Values=trainee-30246-matinee-ec2-app-01" "Name=instance-state-name,Values=pending,running,stopping,stopped" --query "Reservations[].Instances[].InstanceId" --output text
$id
```

Since the rebuild of 22 Dec it is `i-0f1473b1be016485e` (also `terraform output instance_id` in
`infra/terraform/prod`).

### 1.2 Shell on the server

```powershell
aws ssm start-session --target $id --region us-east-1
```

Then `bash` (the session starts in `sh`) and `alias k='sudo k3s kubectl'`. Check:

```bash
k get nodes                     # Ready
k -n argocd get applications    # all Synced and Healthy
```

The session ends after 20 minutes without input; start it again.

### 1.3 Admin UIs through a port forward

The academy policy allows only the document `AWS-StartPortForwardingSession`, which forwards a laptop port to a port
on the server itself (ADR-060). So a UI is reached in one or two hops:

| UI | On the server | Laptop forward (second terminal) | Open |
|---|---|---|---|
| Prometheus (and its alerts page) | node port 30090, always there | `--parameters portNumber=30090,localPortNumber=9091` | http://localhost:9091/alerts |
| Argo CD | PROD shell: `k -n argocd port-forward svc/argocd-server 8443:443` | `--parameters portNumber=8443,localPortNumber=8443` | https://localhost:8443 (self-signed; user `admin`, password: `k -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' \| base64 -d`) |
| RabbitMQ | PROD shell: `k -n data port-forward svc/rabbitmq 15672:15672` | `--parameters portNumber=15672,localPortNumber=15672` | http://localhost:15672 (user `matinee`, password in Secret `rabbitmq-password` of namespace `data`) |

The laptop forward, in full:

```powershell
aws ssm start-session --target $id --region us-east-1 --document-name AWS-StartPortForwardingSession --parameters portNumber=30090,localPortNumber=9091
```

For the laptop Grafana the Prometheus forward must run in WSL instead (§6.1). Both terminals stay open while the UI is
used; Ctrl+C ends the forward.

DEV needs no forward: http://argocd.matinee.local, http://prometheus.matinee.local, http://mailpit.matinee.local
(Windows hosts file → `192.168.56.10`) and Jenkins at http://192.168.56.10:8081.

## 2. Start and stop

### 2.1 The schedule

EventBridge Scheduler starts the server at 09:00 and stops it at 19:00 Asia/Dhaka (ADR-056). The start lists the
working days of the project, 21–24 and 28–29 Dec 2026, so a holiday (Fri 25 Dec) is not started (ADR-069); the stop
runs Monday to Friday. Inside the day, the server runs two scheduled jobs: the data export at 18:00 (§9) and the
backup at 18:30 (`07-recovery.md` §1). Do not stop, restart or deploy between 17:55 and 18:35.

Check the schedules (laptop):

```powershell
aws scheduler get-schedule --region us-east-1 --group-name trainee-30246-matinee-schedgroup-main --name trainee-30246-matinee-sched-start --query "[State,ScheduleExpression,ScheduleExpressionTimezone]"
aws scheduler get-schedule --region us-east-1 --group-name trainee-30246-matinee-schedgroup-main --name trainee-30246-matinee-sched-stop --query "[State,ScheduleExpression,ScheduleExpressionTimezone]"
```

To change the days or times, change `start_cron` / `stop_cron` in `infra/terraform/prod/scheduler.tf` and run
`terraform plan` / `apply` there; a hand change in the console would be undone by the next apply.

### 2.2 Start by hand

Outside the schedule (a weekend check, a start after a stop by hand), laptop:

```powershell
aws ec2 start-instances --region us-east-1 --instance-ids $id
aws ec2 wait instance-status-ok --region us-east-1 --instance-ids $id
```

The wait returns when both status checks pass (about 2–3 min). k3s starts by itself and Argo CD brings every
Application back; check in a PROD shell that `k -n argocd get applications` shows all Synced and Healthy (about 4 min
after the boot, `07-recovery.md` §3.1). Then find the new public IP (§3). The 19:00 stop still applies.

### 2.3 Stop by hand

```powershell
aws ec2 stop-instances --region us-east-1 --instance-ids $id
aws ec2 wait instance-stopped --region us-east-1 --instance-ids $id
```

A stop before 18:30 skips that day's backup: take one first (`07-recovery.md` §1.3). The volumes are kept; Redis
holds (5 min each) are lost. The CloudWatch watchdog alarms stay OK while the server is stopped (missing data counts
as OK, ADR-064).

## 3. Public IP

The server has no Elastic IP (not allowed), so its public IP changes at every start. Laptop:

```powershell
$ip = aws ec2 describe-instances --region us-east-1 --instance-ids $id --query "Reservations[].Instances[].PublicIpAddress" --output text
$ip
curl.exe -sk -o NUL -w "%{http_code}`n" "https://$ip/api/catalog/movies"
```

`200` means the gateway, catalog-svc and MongoDB answer. Open `https://<ip>/` in the browser: the certificate is
self-signed (ADR-027), so accept the warning once; `http://` redirects to `https://`. Anything that keeps the address
(a bookmark, a test script) needs it again after each start.

## 4. Deploy and roll back

### 4.1 A release

Every change reaches DEV and PROD through Git (ADR-016, ADR-058); nobody runs `kubectl apply` or changes an image tag
by hand.

1. Merge the pull request to `main`.
2. Jenkins job `services` (DEV VM, http://192.168.56.10:8081) polls `main` every 5 min. It builds only the
   components whose image tag (the 7-character id of the last commit that changed the folder) is not in ECR yet:
   gitleaks, lint and unit tests, Semgrep, image build, Trivy (fixable HIGH and CRITICAL fail the build, ADR-066),
   push to ECR.
3. **Deploy to DEV**: Jenkins commits the new tags to the DEV overlays, waits until Argo CD runs them in DEV
   (fails fast on `Degraded`, ADR-074; see §11), then smoke-tests DEV through the gateway.
4. **Approve PROD**: the build waits up to 30 min for *Deploy to PROD* on the build page. Before approving, re-scan
   the tags with Trivy (§4.2) if the last scan of these images is older than a day.
5. **Deploy to PROD**: Jenkins commits the same tags to the PROD overlays as `refs #<ticket> deploy prod <component>
   <tag>`. Argo CD in PROD picks the commit up within 3 min. The APIs and the frontend are Argo Rollouts: 20 % of the
   traffic to the new pods, an analysis (5xx share ≤ 5 %, p95 ≤ 2.5 s, from at least 20 requests in 2 min), then
   50 %, a second analysis, then 100 % (ADR-061). A failed analysis aborts the release and sends all traffic back to
   the old pods.

Watch it in a PROD shell (`<svc>` = the component, e.g. `booking-svc`):

```bash
k -n argocd get application <svc> -o jsonpath='{.status.sync.status} {.status.health.status} {.status.summary.images}{"\n"}'
k -n matinee get rollout <svc> -o jsonpath='{.status.phase} step {.status.currentStepIndex}: {.status.message}{"\n"}'
k -n matinee get analysisrun --sort-by=.metadata.creationTimestamp | tail -3
```

Done when the Application is `Synced Healthy` with the new tag and the Rollout is `Healthy`. Also watch the
*Service RED* dashboard of that service (§6.2) during the canary.

A re-run (*Build Now*) builds nothing that is already in ECR and finishes the promotion of the tags that are in ECR but
not yet in the PROD overlay, with the same gates (ADR-067).

Changes to `deploy/platform/` or `deploy/argocd/` do not go through Jenkins: both Argo CDs follow `main`, so DEV and
PROD get them right after the merge. Merge those before 17:55 or after 18:35.

### 4.2 Re-scan the PROD images

Jenkins scans each image when it is built; new CVEs are found later. Re-scan the tags that PROD runs (laptop, repo
root, Docker Desktop running; #661191, ADR-075):

```powershell
$reg = '072262450408.dkr.ecr.us-east-1.amazonaws.com'
$env:TRIVY_USERNAME = 'AWS'; $env:TRIVY_PASSWORD = aws ecr get-login-password --region us-east-1
$out = "$env:TEMP\trivy-prod"; New-Item -ItemType Directory -Force $out | Out-Null
$imgs = [ordered]@{}
Get-ChildItem deploy\apps\*\overlays\prod\kustomization.yaml | ForEach-Object { $imgs[$_.Directory.Parent.Parent.Name] = (Select-String -Path $_.FullName -Pattern 'newTag: "(.+)"').Matches[0].Groups[1].Value }
foreach ($k in $imgs.Keys) {
  docker run --rm -e TRIVY_USERNAME -e TRIVY_PASSWORD -v trivy-cache:/root/.cache/trivy -v "${out}:/out" aquasec/trivy:0.77.0@sha256:2549d88efbca87517ad102cbd43e741624b5ecd04cb86fa17798774f5a80844c image --scanners vuln,secret --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 --quiet --format table --output "/out/$k.txt" "$reg/trainee-30246-matinee-ecr-${k}:$($imgs[$k])"
  "{0,-18} {1}  {2}" -f $k, $imgs[$k], $(if ($LASTEXITCODE -eq 0) { 'clean' } else { "FINDINGS (exit $LASTEXITCODE)" })
}
Remove-Item Env:TRIVY_PASSWORD
```

One line per image (8): `clean`, or `FINDINGS` with the table in `%TEMP%\trivy-prod\<component>.txt`. A finding is
fixed by a new commit to that component (a newer base image or library); the new tag then goes through §4.1.

### 4.3 Roll back

- **The canary fails**: nothing to do for the users, Argo Rollouts has already sent all traffic back. So that Git
  matches PROD again, revert the Jenkins commit `refs #<ticket> deploy prod <svc> <tag>` on `main` (a pull request
  with GitHub's *Revert* button). Argo CD then syncs the old tag, which is already running, so nothing restarts.
- **The release passed but is wrong**: the same revert. It starts a canary of the old version (§4.1).
- **Stop a canary now**, before its analysis does (PROD shell):

  ```bash
  k -n matinee patch rollout <svc> --subresource=status --type=merge -p '{"status":{"abort":true}}'
  ```

  All traffic goes back to the old pods at once; then revert in Git as above. (The same as `kubectl argo rollouts
  abort`; the plugin is not installed on the server.)

Tested 17 Dec (#661171) and 21 Dec (Checkpoint 3: PR #76 and its revert PR #77), see `07-recovery.md` §2.2.

## 5. Rebuild

A new server from nothing, with the data restored from S3: `07-recovery.md` §2.1 (measured about 15 min, target
30 min). Only a new server, to roll out a changed `install-k3s.sh` or AMI: `infra/terraform/prod/README.md`,
"Rebuild the server". Either way the instance ID and the public IP change (§1.1, §3).

## 6. Dashboards and logs

### 6.1 Grafana

Grafana runs on the laptop (ADR-044); it only shows data, so alerts do not depend on it. WSL:

```bash
cd /mnt/c/Users/BJIT/Desktop/matinee/deploy/grafana && docker compose up -d
```

For PROD, a second WSL terminal holds the Prometheus forward (the AWS CLI there uses the Windows credentials, see
`deploy/grafana/README.md`):

```bash
aws ssm start-session --region us-east-1 --target <instance-id> --document-name AWS-StartPortForwardingSession --parameters portNumber=30090,localPortNumber=9091
```

Open http://localhost:3000, folder *Matinee*, and pick DEV or PROD in the *Environment* drop-down.

### 6.2 What each dashboard answers

| Dashboard | Look here when | Normal |
|---|---|---|
| Platform overview (home) | Something is wrong, but what? | Every target up; node memory below 90 %; no pod restarting; ready replicas = wanted |
| Service RED | One service misbehaves, or during its canary | 5xx near 0; p95 well under 500 ms; stable and canary pods both answering |
| RabbitMQ | E-tickets are late, or `QueueGrowing` / `DeadLetterQueueNotEmpty` | Ready near 0, 1 consumer, DLQ 0 |
| SLO | How much error budget is left (§8.1) | Both SLOs above the objective, budget left > 0 |

Prometheus data is kept 7 days or 1 GB, and the server is off at night, so graphs have gaps outside 09:00–19:00.

### 6.3 Logs

Live, from the pods (PROD shell or DEV VM shell):

```bash
k -n matinee logs -l app.kubernetes.io/name=<svc> --tail=100 --prefix     # all pods of a service
k -n matinee logs <pod> --previous                                        # the container that crashed
k -n data logs postgres-0 --tail=50                                       # a data store
```

Kept 7 days, also while the server is off: Fluent Bit sends every container's log to CloudWatch Logs, one group
per component, `/trainee-30246/matinee/<component>` (frontend, user-svc, catalog-svc, booking-svc, payment-svc,
notification-svc; others in `fluent-bit`; ADR-059). Laptop:

```powershell
aws logs tail /trainee-30246/matinee/booking-svc --region us-east-1 --since 1h
aws logs tail /trainee-30246/matinee/booking-svc --region us-east-1 --since 1h --filter-pattern '\"<request-id>\"'
```

The services log JSON, one line per request, with the `X-Request-ID`; one ID followed through every service shows
the whole path of a request. (The `\"` is for PowerShell 5.1, which drops plain inner quotes.)

## 7. Alerts

Where they arrive: PROD alerts go by email through SNS, subject `[FIRING] <alert> (prod)` and `[RESOLVED] …` when
they clear; the body has the summary, the labels and a *Runbook* link to the entry below. DEV alerts go to Mailpit,
http://mailpit.matinee.local. `critical` = users are affected now; `warning` = act within the working day.

See what is firing now: Prometheus *Alerts* page (§1.3), or in a PROD shell:

```bash
k -n monitoring exec prometheus-alertmanager-0 -- amtool alert query --alertmanager.url=http://localhost:9093
```

Silence an alert during planned work (it still shows in Prometheus, but sends no email):

```bash
k -n monitoring exec prometheus-alertmanager-0 -- amtool silence add alertname=<alert> --duration=1h --comment="<why>" --alertmanager.url=http://localhost:9093
```

`<svc>`, `<pod>`, `<ns>` below come from the alert's labels in the email.

### 7.1 ServiceNotServing

*critical, 2 min.* No pod of `<service>` answers `GET /metrics`: scaled to 0, every pod crashed, or none is ready.

Check (PROD shell):

```bash
k -n matinee get rollout,pods -l app.kubernetes.io/name=<service>
k -n matinee describe pod <pod> | tail -20          # Events
k -n argocd get application <service>
```

Do:

| You see | Do |
|---|---|
| 0 replicas | Stopped on purpose? Start it again (§10) |
| `CrashLoopBackOff` | §7.2 |
| `Pending` | Not enough memory on the node: §7.8 |
| `ImagePullBackOff` | The tag is not in ECR: `aws ecr describe-images --region us-east-1 --repository-name trainee-30246-matinee-ecr-<service> --image-ids imageTag=<tag>`; revert the PROD commit that set it (§4.3) |
| `Running` but not ready | A store it needs is down: `k -n data get pods`, then §7.4 |

A single pod that dies is replaced by the Rollout in seconds and does not fire this alert (`07-recovery.md` §2,
scenario 1).

### 7.2 PodCrashLooping

*critical, 5 min.* A container keeps restarting.

Check:

```bash
k -n <ns> logs <pod> -c <container> --previous      # the last lines before the crash
k -n <ns> describe pod <pod> | grep -A5 "Last State"
```

Do: `OOMKilled` in *Last State* → §7.9. A missing or wrong secret or setting in the log → fix the Secret (§8.2) or the
manifest in Git. "connection refused" to a store → fix the store first (§7.4); the pod recovers by itself. A new
version that does not start → its canary never gets healthy; revert (§4.3).

### 7.3 DeploymentUnavailable

*warning, 10 min.* A Deployment has fewer pods than wanted: Argo CD, Traefik, External Secrets, Argo Rollouts,
CoreDNS, local-path, metrics-server, Prometheus, kube-state-metrics (our own services are Rollouts, §7.1).

Check and do:

```bash
k -n <ns> get deploy <deployment>; k -n <ns> get pods
k -n <ns> describe pod <pod> | tail -20
k -n <ns> rollout restart deploy/<deployment>       # when the pod is stuck and the events show no cause
```

If it is Argo CD (`argocd-*`), Git changes do not reach the cluster until it is back; if it is External Secrets,
Secrets are not refreshed. Both keep the running apps up.

### 7.4 StatefulSetUnavailable

*critical, 10 min.* A data store (`postgres`, `mongo`, `redis`, `rabbitmq` in `data`) or Alertmanager has no ready pod.
A deleted store pod comes back in seconds (`07-recovery.md` §3.1), so 10 min means it is stuck.

Check:

```bash
k -n data get pods,pvc
k -n data describe pod <statefulset>-0 | tail -20
k -n data logs <statefulset>-0 --tail=50
df -h /mnt/data
```

Do: data volume full → §7.7. Pod `Pending` → memory (§7.8). The store starts but reports damaged data → restore that
store from S3 (`07-recovery.md` §1.4). While PostgreSQL is down, bookings, logins and payments fail; while RabbitMQ is
down, bookings continue and the events wait in the outbox.

### 7.5 DeadLetterQueueNotEmpty

*warning, 1 min.* A message in `notification.booking-confirmed.dlq`: notification-svc failed it 6 times or rejected
it. The booking itself is confirmed; only its e-ticket email is missing.

Check: why it failed, in notification-svc's log, and the message itself in the RabbitMQ UI (§1.3): *Queues* →
`notification.booking-confirmed.dlq` → *Get messages*, with *Ack mode* "Nack message requeue true" so it stays.

```bash
k -n matinee logs -l app.kubernetes.io/name=notification-svc --since=1h | grep -i error
```

Do: fix the cause (a bug: new commit, §4.1). Note the booking IDs from the messages, then empty the queue so the alert
clears:

```bash
k -n data exec rabbitmq-0 -- rabbitmqctl purge_queue notification.booking-confirmed.dlq
```

### 7.6 QueueGrowing

*warning, 5 min.* More than 20 messages waiting in a queue, and more than 15 min ago.

```bash
k -n data exec rabbitmq-0 -- rabbitmqctl -q list_queues name messages_ready messages_unacknowledged consumers
```

`consumers` 0 → notification-svc is down: §7.1, or start it again if it was stopped on purpose (§10). `consumers` 1 →
it is slow: its log (§6.3) and memory (§7.9). Nothing is lost while the queue waits; it empties in seconds once the
consumer runs (38 s for 20 messages, `07-recovery.md` §3.1).

### 7.7 DiskAlmostFull

*warning, 10 min.* A disk of the server is more than 80 % full: `/` (root, 20 GB: OS, k3s, images) or `/mnt/data`
(10 GB: the volumes of the stores and Prometheus).

```bash
df -h / /mnt/data
sudo du -xh --max-depth=2 /mnt/data/local-path | sort -h | tail -5
sudo k3s crictl images | wc -l
```

Do: root full of old images → `sudo k3s crictl rmi --prune` (deletes images no container uses) and
`sudo journalctl --vacuum-size=200M`. Data volume → the biggest folder names the store; Prometheus is capped at 1 GB.
Growing a volume must stay within the academy rule (gp3, at most 30 GB).

### 7.8 NodeMemoryHigh

*warning, 10 min.* More than 90 % of the server's 4 GiB used (2 GiB swap behind it).

```bash
free -m
k top pods -A --sort-by=memory | head -12
```

Do: the top pods name the cause. One pod far above its usual use → §7.9. A load test or data generator running →
let it finish or stop it. Next steps if nothing helps: pods start to be evicted, then `PodCrashLooping` or
`ServiceNotServing`.

### 7.9 ContainerMemoryNearLimit

*warning, 10 min.* A container uses more than 90 % of its memory limit; at 100 % it is killed (`OOMKilled`).

```bash
k -n <ns> top pod <pod> --containers
```

Do: rising for hours without more traffic (a leak) → restart it: a service

```bash
k -n matinee patch rollout <svc> --type merge -p "{\"spec\":{\"restartAt\":\"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"}}"
```

or a store `k -n data delete pod <pod>` (back in seconds). Rising with traffic → raise the limit in the component's
manifest in Git (its `resources`), within what the node has (§7.8).

### 7.10 JobFailed

*warning.* A Job started in the last hour failed. The alert clears by itself one hour after the Job started; the
failed Job stays for its log.

```bash
k -n <ns> logs job/<job_name> --all-containers --tail=50
k -n <ns> describe job <job_name> | tail -10
```

| Job | Do |
|---|---|
| `backup-*` (`data`) | Fix the cause, then take a backup by hand (`07-recovery.md` §1.3) |
| `restore-*` (`data`) | `07-recovery.md` §1.4 |
| `data-export-*` (`matinee`) | §9.4, then export the day again (§9.3) |
| any other CronJob's Job | Fix, then run it again: `k -n <ns> create job --from=cronjob/<cronjob> <cronjob>-rerun-1` |

### 7.11 BookingApiErrorBudgetBurn

*critical* (page: the 7-day error budget would be gone in about 12 h at this rate) or *warning* (ticket: gone before
the 7 days end). More booking API requests fail with 5xx than the SLO allows (§8.1).

Check: Grafana *Service RED*, booking-svc: which routes fail. In Prometheus:

```promql
sum by (route, status) (rate(http_requests_total{service="booking-svc",status=~"5.."}[5m]))
```

Then booking-svc's log (§6.3), and the stores and services it calls: `k -n data get pods`, `k -n matinee get pods`.

Do: a release in the last hour (`k -n matinee get rollout booking-svc`, the newest `deploy prod` commit on `main`) →
roll it back (§4.3). A store down → §7.4. Payment or catalog failing → that service's log. A ticket can wait for the
working day; a page cannot.

### 7.12 BookingApiLatencyBudgetBurn

*critical* or *warning*, as §7.11. Too many booking API requests take longer than 500 ms.

```promql
histogram_quantile(0.95, sum by (le, route) (rate(http_request_duration_seconds_bucket{service="booking-svc"}[5m])))
```

Check the slow routes, then: node memory and swap (§7.8), CPU throttling on the *Service RED* dashboard, PostgreSQL's
log, a load test running. Do: as §7.11; a release that made it slower is rolled back (§4.3).

### 7.13 EC2 system check alarm

CloudWatch alarm `trainee-30246-matinee-alarm-ec2-system`, email from AWS. AWS's side of the server (host hardware,
power, network) failed for 2 min. The alarm already asked AWS to **recover** the server to a healthy host; the volumes,
the instance ID and the public IP are kept (ADR-064).

```powershell
aws ec2 describe-instance-status --region us-east-1 --instance-ids $id --include-all-instances
aws cloudwatch describe-alarm-history --region us-east-1 --alarm-name trainee-30246-matinee-alarm-ec2-system --max-items 5
```

Do: when both status checks are `ok`, check the Applications (§1.2) and the site (§3). If the recovery fails, stop and
start the server (§2), which also moves it to a new host; if that fails, rebuild (§5).

### 7.14 EC2 instance check alarm

CloudWatch alarm `trainee-30246-matinee-alarm-ec2-instance`. The server itself (kernel, memory, network inside the OS)
failed for 3 min; the alarm has already **rebooted** it. Measured: 105 s outage, all Applications Healthy in about
4 min (`07-recovery.md` §3.1).

```powershell
aws ec2 get-console-output --region us-east-1 --instance-id $id --latest --output text
```

Do: the end of the console output shows why (out of memory, kernel panic). Check the Applications (§1.2). If it fires
again, look at memory (§7.8) and stop and start the server (§2); if that fails, rebuild (§5).

## 8. Service level and secrets

### 8.1 The service level and how it is measured

| SLO | Objective | Error budget, 7 days |
|---|---|---|
| Availability | 99.5 % of booking API requests (`/api/booking/*`) return a non-5xx status | 0.5 % of requests may fail |
| Latency | 95 % of booking API requests complete in under 500 ms | 5 % may be slower |

- Measured from booking-svc's own metrics (`http_requests_total`, `http_request_duration_seconds`), scraped every
  30 s. 4xx (seat taken, payment declined) count as answers, not failures. `/healthz`, `/readyz`, `/metrics` are not
  counted.
- Window: 7 days. The server runs 09:00–19:00 on working days, so the SLO covers those hours only: no samples, no
  requests outside them.
- Sloth v0.16.0 turns the spec `deploy/platform/monitoring/slo/booking-svc.yaml` into recording rules and the two
  burn-rate alerts (ADR-063): page at a burn rate of 13.44 over 1 h and 5 min or 3.5 over 6 h and 30 min; ticket at
  1.4 over 1 day and 2 h or 0.98 over 3 days and 6 h.

Read it: Grafana dashboard *SLO* (§6.1), or in Prometheus:

```promql
1 - slo:sli_error:ratio_rate1w{sloth_service="booking-svc"}                  # SLI over 7 days, per SLO
slo:period_error_budget_remaining:ratio{sloth_service="booking-svc"}         # budget left (1 = all, < 0 = overspent)
slo:current_burn_rate:ratio{sloth_service="booking-svc"}                     # burn rate now (1 = exactly on budget)
```

Change an SLO: edit the spec, run `sh deploy/platform/monitoring/slo/generate.sh` in WSL (Docker), commit the spec and
the regenerated `prometheus-values-slo.yaml` together. Never edit the generated file.

After a rebuild Prometheus starts empty, so the 7-day numbers start again.

### 8.2 Rotate a secret

PROD secrets live in SSM Parameter Store as SecureString `/trainee-30246/matinee/<name>` (13; ADR-020, ADR-053).
External Secrets copies them into Kubernetes Secrets every hour, or at once on request. A changed Secret does not
reach a running pod: the pod must restart. And a store keeps the password it was given on its first start, so a
database login must also be changed inside the store. DEV has its own values (SealedSecrets, `scripts/seal-dev-secrets.sh`).

| SSM parameter | Kubernetes Secret (namespace) | Used by | Extra step |
|---|---|---|---|
| `user-svc-db-password`, `booking-svc-db-password`, `payment-svc-db-password` | `postgres-passwords` (data) and `<svc>-db` (matinee) | that service | `ALTER ROLE <svc>_svc` (below) |
| `etl-reader-db-password` | `postgres-passwords` (data), `data-export-db` (matinee) | data export | `ALTER ROLE etl_reader`; the CronJob reads it at its next run |
| `postgres-password` | `postgres-passwords` (data) | PostgreSQL admin, backup and restore | `ALTER ROLE postgres` |
| `catalog-svc-db-password` | `mongo-passwords` (data), `catalog-svc-db` (matinee) | catalog-svc, catalog seed | `db.changeUserPassword('catalog_svc', …)` in database `catalog` |
| `mongo-root-password` | `mongo-passwords` (data) | MongoDB `admin`, backup and restore | `db.changeUserPassword('admin', …)` in database `admin` |
| `redis-password` | `redis-password` (data, matinee) | Redis, booking-svc | Restart `redis-0` (it reads the password at start; open holds are lost), then booking-svc |
| `rabbitmq-password` | `rabbitmq-password` (data, matinee) | RabbitMQ user `matinee`, booking-svc, notification-svc | `rabbitmqctl change_password matinee …` |
| `jwt-private-key`, `jwt-public-key` | `jwt-private-key`, `jwt-public-key` (matinee) | user-svc signs, user-svc and booking-svc verify | Change both together; restart both services; every user must log in again |
| `github-deploy-key-argocd` | repository Secret `repo-matinee` (argocd) | Argo CD reads Git | ADR-051 |

Example, the payment-svc database password:

1. Laptop: write a new random value to SSM. It goes through a temporary file, never on a command line, and is not
   printed.

   ```powershell
   $b = New-Object byte[] 24; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
   $f = New-TemporaryFile; [IO.File]::WriteAllText($f, -join ($b | ForEach-Object { $_.ToString('x2') }))
   aws ssm put-parameter --region us-east-1 --name /trainee-30246/matinee/payment-svc-db-password --type SecureString --overwrite --value "file://$f" --query Version
   Remove-Item $f; Remove-Variable b
   ```

   `.env` still holds the old value: put the new one there too, or a later run of `scripts/put-prod-secrets.sh`
   writes the old one back.
2. PROD shell: copy it into the two Secrets now, and check both say `SecretSynced`:

   ```bash
   k -n data annotate externalsecret postgres-passwords force-sync=$(date +%s) --overwrite
   k -n matinee annotate externalsecret payment-svc-db force-sync=$(date +%s) --overwrite
   k -n data get externalsecret postgres-passwords; k -n matinee get externalsecret payment-svc-db
   ```

3. Change it in PostgreSQL. The value goes from the Secret to `psql` through a pipe, so it is not shown:

   ```bash
   k -n data get secret postgres-passwords -o jsonpath='{.data.PAYMENT_SVC_DB_PASSWORD}' | base64 -d \
     | { read -r pw; printf "ALTER ROLE payment_svc PASSWORD '%s';\n" "$pw"; } \
     | k -n data exec -i postgres-0 -- psql -U postgres -q
   ```

4. Restart payment-svc so its pods read the new Secret (one pod at a time, no canary):

   ```bash
   k -n matinee patch rollout payment-svc --type merge -p "{\"spec\":{\"restartAt\":\"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"}}"
   k -n matinee get rollout payment-svc -w        # Healthy again; Ctrl+C
   ```

5. Check: a booking with payment works (§3 address in the browser), and payment-svc's log has no
   `password authentication failed`.

Between steps 3 and 4 the old pods keep their open connections; a new connection with the old password fails, so do
steps 3 and 4 right after each other.

## 9. The daily data job

Flow: CronJob `data-export` (namespace `matinee`, 18:00 Asia/Dhaka Mon–Fri) exports one Dhaka day of
bookings and shows to `s3://trainee-30246-matinee-s3-data-raw/` and the Databricks volume
`/Volumes/workspace/matinee/landing/`, then starts the job `matinee-daily` (bronze → silver → gold)
with `date=YYYY-MM-DD`. Details: `data/export/README.md`, `data/databricks/README.md`.

Where commands run:

- **PROD**: Session Manager shell on `trainee-30246-matinee-ec2-app-01`, `k` = `sudo k3s kubectl`.
- **Laptop**: Databricks CLI with profile `dbc-2c9a16a8-794f`. In Git Bash put `MSYS_NO_PATHCONV=1` in front.

### 9.1 Check today's run

1. PROD: `k -n matinee get jobs -l app.kubernetes.io/name=data-export` — the newest Job is Complete.
   Its log ends with a `summary` line: bookings, shows, files written and the Databricks `run_id`.
2. Databricks: Jobs & Pipelines → `matinee-daily` → Runs: the run for the day is green (bronze, silver, gold).
3. SQL editor: `SELECT * FROM workspace.matinee.data_checks WHERE export_date = '<day>'` — 14 rows, all `passed`.
4. Dashboard "Matinee daily bookings" shows the day.

### 9.2 Re-run a day

Safe at any time: bronze replaces that day, silver MERGEs by `booking_id` / `show_id` (a newer
`updated_at` wins), gold is rebuilt from silver. Running a day twice gives the same numbers (proven
22 Dec, #661193).

```powershell
databricks jobs list -p dbc-2c9a16a8-794f        # id of matinee-daily
databricks jobs run-now -p dbc-2c9a16a8-794f --json '{"job_id": <id>, "job_parameters": {"date": "2026-12-18"}}'
```

(`databricks bundle run matinee_daily --params date=…` works too, but needs `BUNDLE_VAR_alert_email` set.)

### 9.3 Backfill a past day

A day that was never exported (server off, export failed): run the export for that date on PROD. It
writes the files and starts the Databricks job itself.

```bash
k -n matinee create job --from=cronjob/data-export export-2026-12-15 --dry-run=client -o yaml \
  | k set env --local -f - EXPORT_DATE=2026-12-15 -o yaml | k apply -f -
k -n matinee logs -f job/export-2026-12-15
```

Raw files in S3 are never replaced (`IfNoneMatch`); a second export of the same day keeps the first
files (`"kept"` in the summary).

### 9.4 Fix a failed day

The failure email names the run and the task.

| Failed task | Meaning | Fix |
| --- | --- | --- |
| bronze | No files for that day in the volume | Backfill the day (9.3) |
| silver | A data check failed; silver and gold keep the last good numbers | SQL: `SELECT * FROM workspace.matinee.data_checks WHERE export_date = '<day>' AND NOT passed` names the check and the values. Fix the cause (a bad row in the source, a partial export), put the right file in the volume (or delete the day's folder and export again), then re-run (9.2) |
| gold | Unexpected; silver is already correct | Re-run the day (9.2) |
| export Job in PROD | `JobFailed` alert (Prometheus → SNS) | `k -n matinee logs job/<name>`; then export the day again (9.3) |

### 9.5 Rebuild silver and gold from raw

When silver or gold is wrong or lost. Raw (S3 data-raw and the volume) is the source of truth; every
derived table is created again by the job.

1. SQL editor (keep a copy to compare): `CREATE OR REPLACE TABLE workspace.matinee.before_<t> AS SELECT * FROM workspace.matinee.<t>` for the silver and gold tables.
2. Drop `gold_daily_kpis`, `gold_daily_show_occupancy`, `gold_daily_movie_sales`, `silver_shows`,
   `silver_bookings`, `data_checks`, `bronze_manifests`, `bronze_shows`, `bronze_bookings`.
3. Run the job once per day in the volume, oldest first (9.2); list the days with
   `databricks fs ls dbfs:/Volumes/workspace/matinee/landing/bookings -p dbc-2c9a16a8-794f`.
4. Compare: for each table, `SELECT * FROM before_<t> EXCEPT ALL SELECT * FROM <t>` and the reverse return 0 rows. Then drop the `before_` copies.

Proven 22 Dec (#661194): 9 tables dropped, 4 days (15, 17, 18, 21 Dec) rebuilt by four UI runs in 3 min 42 s of job time (06:10–06:17 UTC); all five
silver and gold tables identical to before (320 bookings, 44 shows, 24 + 44 + 4 gold rows, 0 differences). The same evening the 18:00 export added 22 Dec (run 828427082762375, 1 min 23 s). If the dashboard still shows old numbers after a run, click Refresh: it keeps cached query results until then.

## 10. Stop a service on purpose

Argo CD self-heal undoes a hand change within seconds, on the service's Application and on `root` (made by
`infra/bootstrap/install-argocd.sh`, not from Git; it puts the child Application back). To keep a service
stopped, for a test or maintenance, switch auto-sync off on both first. PROD shell, `k` = `sudo k3s kubectl`;
`<svc>` is the Application and Rollout name, e.g. `notification-svc`.

```bash
k -n argocd patch application root --type merge -p '{"spec":{"syncPolicy":{"automated":null}}}'
k -n argocd patch application <svc> --type merge -p '{"spec":{"syncPolicy":{"automated":null}}}'
k -n matinee scale rollout <svc> --replicas=0
k -n argocd get applications root <svc> -o custom-columns=NAME:.metadata.name,AUTO:.spec.syncPolicy.automated
```

`AUTO` shows `<none>` for both. While auto-sync is off, Git changes to that service and to any Application do
not reach PROD, so switch it back on the same day. Expect `ServiceNotServing` after 2 min; for notification-svc
the events wait in `notification.booking-confirmed` (`QueueGrowing` above 20 ready) and bookings carry on.

Start it again: switch `root`'s auto-sync back on. `root` puts the child Application back from Git (auto-sync
on), and the child puts the Rollout back to its replica count. Waiting events are delivered in seconds.

```bash
k -n argocd patch application root --type merge -p '{"spec":{"syncPolicy":{"automated":{"prune":true,"selfHeal":true}}}}'
k -n argocd get applications root <svc>            # Synced, Healthy
k -n data exec rabbitmq-0 -- rabbitmqctl -q list_queues name messages_ready messages_unacknowledged
```

Tested 23 Dec (#661188): notification-svc stopped 10 min, 20 bookings in that time, queue empty 38 s after the
switch, 20 e-tickets (`07-recovery.md` §3.1).

A data store pod (`postgres-0`, `rabbitmq-0`) needs none of this: deleted, it is made again by its StatefulSet in
seconds.

## 11. A release stops in DEV

The `services` build fails in "Deploy to DEV" when an Argo CD Application stays `Degraded` for about 45 s, or is
not Synced and Healthy on the new image after 15 min (ADR-074). PROD is not touched: the PROD overlay changes only
after the approval. The log names the component (`<svc>`) and its last Argo CD state. DEV VM shell
(`vagrant ssh` from `infra/dev-vm`), `k` = `sudo k3s kubectl`:

```bash
k -n matinee get rollout,cronjob,pods -l app.kubernetes.io/name=<svc>
k -n matinee get rollout <svc> -o jsonpath='{.status.message}{"\n"}'
k -n matinee get analysisrun --sort-by=.metadata.creationTimestamp | tail -3
```

| What you see | Cause | Do |
|---|---|---|
| Rollout `Degraded`, message `RolloutAborted … analysis … Error … connection refused` | Prometheus did not answer during the canary check (more than 10 tries, ~5 min) | `k -n monitoring get pods`; when `prometheus-server` is Ready, retry (below) |
| Rollout `Degraded`, message `RolloutAborted … Failed` | The canary was too slow or gave too many 5xx: the release is bad | Fix the code; a new commit makes a new image. Do not retry |
| Pods `ImagePullBackOff` | The DEV ECR pull token expired | Run the Jenkins job `refresh-ecr-pull-secret`, then retry |
| Pods `CrashLoopBackOff` | The new version does not start | `k -n matinee logs <pod> --previous`; fix the code |

Retry an aborted canary (the same as `kubectl argo rollouts retry`; the plugin is not installed on the VM). The
canary starts again from 20 %:

```bash
k -n matinee patch rollout <svc> --subresource=status --type=merge -p '{"status":{"abort":false}}'
watch -n 15 "sudo k3s kubectl -n argocd get application <svc> -o jsonpath='{.status.sync.status} {.status.health.status} {.status.summary.images}'"
```

When it shows `Synced Healthy` with the new tag, press **Build Now** on `services`. The re-run builds nothing (the
image is already in ECR), finds DEV healthy, smoke-tests it and asks for the PROD approval (ADR-067).

First seen 23 Dec (#664523): build #59 aborted the booking-svc canary because Prometheus restarted under the load
of the image build; build #60 then waited on the aborted Rollout.

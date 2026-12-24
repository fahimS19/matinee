# Matinee — Recovery Plan and Test Report

How each failure is recovered, how long it takes and how much data can be lost. Design: `ARCHITECTURE.md` §6.
Day-to-day steps: `06-runbook.md`.

Sections 1, 2 and 3.2 are written with #661198 from the restore drills of #661187 (22 Dec). Section 3.1 is written
with #661188; the re-test after the fixes with #664523.

Targets (BRD): **RPO ≤ 24 h**, **RTO ≤ 30 min for a full rebuild**. Measured: a full rebuild with the data back in
about 15 min, 0 rows lost against the backup; one database restored in 36 s (§3.2, §3.3).

Shell names used below: *laptop* = PowerShell with the engineer's AWS CLI; *PROD shell* = `aws ssm start-session
--target i-0f1473b1be016485e --region us-east-1`, then `bash` and `alias k='sudo k3s kubectl'`.

## 1. Backup and restore

### 1.1 What is backed up

| Store | Holds | Backup | Kept in S3 |
|---|---|---|---|
| PostgreSQL `users`, `bookings`, `payments` | accounts; bookings, seats and the outbox; payments | `pg_dump -Fc`, one file per database | `s3://trainee-30246-matinee-s3-backup/postgres/date=YYYY-MM-DD/<db>.dump` |
| MongoDB `catalog` | movies, halls, shows | `mongodump --gzip --archive` | `…/mongo/date=YYYY-MM-DD/catalog.archive.gz` |
| Redis | seat holds, 300 s each | none: a lost hold means the user picks the seats again | — |
| RabbitMQ | events not yet consumed | none: queues are durable on the data volume, and booking-svc keeps each event in its outbox until it is published | — |

- When: CronJob `backup` in namespace `data`, 18:30 Asia/Dhaka Monday to Friday, PROD only (ADR-070). The server
  runs 09:00–19:00 on working days, so the 18:30 run is the last thing of each day. No run at weekends and on
  holidays, when the server is off and nothing changes.
- Where: bucket `trainee-30246-matinee-s3-backup` in the `state-bootstrap` stack, so a `terraform destroy` of PROD
  does not delete it. Encrypted (SSE-S3), public access blocked, no versioning; files are deleted after 14 days.
  The date in the key is UTC (18:30 Dhaka = 12:30 UTC, the same day). A second run on the same day replaces that
  day's files.
- Who: the pod uses `role-ec2` through the instance metadata; there is no key.
- A failed run fires `JobFailed` (alert email).

### 1.2 Check the backups

Laptop:

```powershell
aws s3 ls s3://trainee-30246-matinee-s3-backup/ --recursive | Select-Object -Last 8
```

Four files per day: `users.dump`, `bookings.dump`, `payments.dump`, `catalog.archive.gz`. PROD shell, the last runs:

```bash
k -n data get jobs --sort-by=.metadata.creationTimestamp
k -n data logs job/<job> -c upload            # the last lines list today's 4 files
```

### 1.3 Take a backup now

Before a risky change, a rebuild or a restore of one database (so nothing written today is lost). PROD shell:

```bash
k -n data create job --from=cronjob/backup backup-manual-$(date +%H%M)
k -n data wait --for=condition=complete job/backup-manual-<HHMM> --timeout=5m
```

It takes about 30 s and replaces today's files in S3.

### 1.4 Restore

The restore is the suspended CronJob `restore` in `data` (ADR-072). Argo CD keeps it in the cluster, so a rebuilt
server can restore with one command and no file to copy. A Job made from it:

1. `download`: copies the newest `date=` folder (or `RESTORE_DATE`) from S3;
2. `pg-restore`: for each PostgreSQL database in `STORES`, `DROP DATABASE … WITH (FORCE)`, then
   `pg_restore --create`, then prints the row count of every table;
3. `mongo-restore`: if `catalog` is in `STORES`, `mongorestore --drop`.

A restore puts the chosen databases back to the time of the backup: everything written since is lost. Restore only
the store that needs it, and take a backup first (§1.3) if the database still answers.

Everything, newest backup (PROD shell):

```bash
k -n data create job --from=cronjob/restore restore-1
```

One store, or another day (`STORES` is any of `users bookings payments catalog`; the date is the UTC date of the
S3 folder):

```bash
k -n data create job --from=cronjob/restore restore-bookings --dry-run=client -o yaml \
  | sed -e 's/value: users bookings payments catalog/value: bookings/' \
        -e 's/value: latest/value: "2026-12-22"/' \
  | k create -f -
```

Leave out the second `-e` line for the newest backup. Then:

```bash
k -n data wait --for=condition=complete job/restore-bookings --timeout=10m
k -n data logs job/restore-bookings -c pg-restore      # row counts per table
k -n data logs job/restore-bookings -c mongo-restore   # catalog documents
k -n argocd get applications                           # all Synced, Healthy
```

`backoffLimit` is 0: a failed restore is not repeated by itself. Read the log of the failed step
(`-c download`, `-c pg-restore` or `-c mongo-restore`), fix the cause and make a new Job. While a database is
dropped and restored, its service answers 5xx for a few seconds; the connection pool reconnects by itself, no pod
restart is needed.

### 1.5 Volume snapshots

None scheduled: the academy boundary gives no role `ec2:CreateSnapshot` (ADR-049). The engineer can take one from
the laptop before a risky change to the server (`aws ec2 create-snapshot` on the data volume). A restore from a
snapshot has not been tested; the tested path is the S3 dumps.

## 2. Recovery plan per scenario

RTO = how long users are affected. RPO = how much data can be lost. "Measured" values are from §3; the rest are
estimates and say so.

| # | Scenario | Detected by | Recovery | RTO | RPO |
|---|---|---|---|---|---|
| 1 | An app pod dies or is deleted | ServiceNotServing (only pod, 2 min), PodCrashLooping | By itself: the Rollout makes a new pod | 2 pods: 1 request lost; 1 pod: 6.5 s (measured) | 0: the services keep no state |
| 2 | A data store pod dies (`postgres-0`, `mongo-0`, `redis-0`, `rabbitmq-0`) | BookingApiErrorBudgetBurn, StatefulSetUnavailable (10 min) | By itself: the StatefulSet makes the pod again; PostgreSQL, MongoDB and RabbitMQ on the same volume | PostgreSQL 18–19 s (measured); RabbitMQ none for bookings (measured); MongoDB and Redis not tested, expected the same as PostgreSQL | 0: data on the data volume; events wait in the outbox. Redis has no volume: open holds are lost |
| 3 | A consumer stops (notification-svc) | ServiceNotServing, QueueGrowing | Start it again (runbook §10); the queued events are delivered | None for bookings; e-tickets late; queue empty 38 s after the start (measured) | 0: events wait in the durable queue |
| 4 | A database is lost or damaged (dropped, bad data) | Service errors, BookingApiErrorBudgetBurn | Restore that store from S3 (§1.4) | 36 s for the Job, 2 min 27 s outage with the operator (measured, `bookings`) | Since the last backup: ≤ 24 h on working days |
| 5 | The server hangs or its host fails | CloudWatch watchdog alarms (email) | By itself: instance check failed 3 min → reboot; system check failed 2 min → recover to a new host (ADR-064) | Reboot: 105 s outage, all Applications Healthy in about 4 min (measured); plus 2–3 min until the alarm acts | 0: the volumes are kept |
| 6 | The server, its data volume or the network is lost (full rebuild) | Watchdog emails, the site does not answer | `terraform destroy`/`apply` of PROD, Argo CD deploys everything, restore all stores (§2.1) | About 15 min, at most 15 min 21 s (measured; target 30 min) | Since the last backup: ≤ 24 h; 0 with a backup just before (§1.3) |
| 7 | A bad release | Canary analysis (error rate, p95) | By itself: Argo Rollouts aborts at 20 % and sends all traffic back to the stable pods; then revert the PROD commit in Git (§2.2) | Until the abort, the canary's share (20 %) of requests may fail: 94 × 503 in 87 s on 21 Dec; 103 × 503 on 17 Dec while 20 % of the traffic went to the bad version (measured) | 0 |
| 8 | A backup run fails | JobFailed (email) | Read the Job's log, fix, take a backup by hand (§1.3) | None for users | The previous day's backup is the newest until fixed |

What is not covered: the whole AWS region or account failing (one region, one server by design; the backups are in
the same region), and a mistake that is only noticed after the bad data is in every backup of the last 14 days.

### 2.1 Full rebuild

Laptop, `infra/terraform/prod` (same steps as `infra/terraform/prod/README.md`, "Rebuild the server"):

1. If the old server still answers, take a backup (§1.3) so no data is lost.
2. Destroy the PROD stack (the five targets take everything that depends on them; the ECR repositories, SSM
   parameters, CI user and the buckets are kept):

   ```powershell
   terraform destroy -target="aws_vpc.main" -target="aws_ebs_volume.data" -target="aws_iam_role.ec2" -target="aws_iam_role.export" -target="aws_iam_role.scheduler"
   terraform plan -out tfplan; terraform apply tfplan
   ```

3. The new server installs k3s and Argo CD by user-data, and Argo CD deploys every Application from `main`. Watch
   it in a PROD shell: `sudo tail -f /var/log/cloud-init-output.log`, then `k -n argocd get applications`.
4. When Application `backup` is Synced and `postgres-0` and `mongo-0` are Running, restore everything:
   `k -n data create job --from=cronjob/restore restore-1` (§1.4).
5. Check: all Applications Synced and Healthy; the restore log shows the row counts; the site answers on the new
   public IP (`aws ec2 describe-instances --instance-ids <id> --query "Reservations[].Instances[].PublicIpAddress"`).
   The instance ID changes: update it wherever it is used (SSM command, probe).

Prometheus and Grafana history start again after a rebuild, so the 7-day SLO windows restart.

### 2.2 Bad release

The canary aborts by itself; nothing to do for the users. So that Git matches PROD again, revert the Jenkins commit
`refs #<ticket> deploy prod <service> <sha>` on `main` (a pull request with GitHub's Revert button). Argo CD then
syncs the old tag, which is already running, so nothing restarts. To roll back a release that passed the canary
but is wrong, the same revert starts a canary of the old version. Tested 17 Dec (#661171) and 21 Dec (Checkpoint 3,
PR #76 and the revert PR #77).

## 3. Test report

### 3.1 Failure tests (23 Dec 2026, PROD)

Run in PROD (one EC2 t3a.medium with k3s) from 10:03 to 11:12 Asia/Dhaka, while the data generator made real
bookings. During each test a probe on the laptop sent one HTTPS request to the public address about every 1.3 s
and logged the status code. Outage = from the first failed answer to the next good one. Times are Asia/Dhaka.

Before (10:03): 19 Argo CD Applications Synced and Healthy; booking-svc and catalog-svc 2 pods each, the other
services 1; 532 confirmed bookings, 0 unsent outbox rows, both queues empty; every alert rule inactive.

| # | Test | Outage seen by users | Recovery | Data | Alert emails |
|---|---|---|---|---|---|
| 1a | Delete one of the two booking-svc pods (10:18:54) | 1 of 352 requests failed (no answer, 10:19:02) | by itself; new pod ready in about 10 s | — | none |
| 1b | Delete the only user-svc pod (10:25:40) | 6.5 s, 5 × 503 | by itself | — | none (ServiceNotServing waits 2 min) |
| 2 | Delete `postgres-0` (10:33:03); a generator run starts at the same moment | 18.3 s on the seat map: 11 × 500, 3 × 503 | by itself; new pod ready after 12 s; no app pod restarted | 532 → 537 confirmed (the 10:30 run), none lost; the run started in the outage could not register a user and stopped before booking (exit 1) | BookingApiErrorBudgetBurn 10:34; JobFailed for that run |
| 3 | Stop notification-svc (Argo CD auto-sync off, scaled to 0 at 10:41:45); 5 generator runs | none for bookings: 20 confirmed, 3 declined, 2 abandoned | auto-sync back on at 10:51:59; pod up and queue empty at 10:52:37 (≤ 38 s) | events waited in `notification.booking-confirmed` (38 ready at the peak); 20 e-tickets for 20 bookings; dead-letter queue 0 | ServiceNotServing 10:44, resolved 10:54; QueueGrowing 10:50, resolved 10:55 |
| 4 | Delete `rabbitmq-0` (11:02:53) during a generator run | none for bookings: 4 confirmed, 1 abandoned | by itself; outbox empty at 11:03:25 (32 s after the delete) | up to 4 events waited in the outbox, then all sent; 566 confirmed, 4 more e-tickets, queue 0 | none |
| 5 | Reboot the server (`aws ec2 reboot-instances`, 11:06:15) | 104.8 s (11:06:21 → 11:08:06): 17 × no answer, 4 × 502, 6 × 503 | by itself; all 19 Applications Healthy by 11:10:25 (≤ 4 min 10 s) | none lost; a run after the reboot made 5 bookings (571 confirmed), queue 0 | no new alert; JobFailed of test 2 sent again |
| 6 | Bad release (17 Dec, #661171): booking-svc with a wrong `CATALOG_URL` | 103 × 503, while 20 % of the traffic went to the bad version; the stable pods answered the other 80 % | by itself; canary stopped at 20 %, traffic back to stable in about 90 s | — | — |
| 7 | Full rebuild (22 Dec, #661187) | until rebuilt | `terraform apply` + Argo CD + restore Job, about 15 min | 0 rows lost against the last backup | — |

Found:

- Two pods are not quite zero downtime: when a booking-svc pod was deleted, the gateway still sent one request to
  it while it shut down. A short `preStop` sleep would close the gap; not changed before the freeze.
- A service with one pod (user-svc, payment-svc, notification-svc, frontend) is unavailable for a few seconds
  when its pod is replaced.
- A plain `kubectl scale` cannot stop a service in PROD: Argo CD self-heal on `root` and on the service's
  Application puts it back within seconds. Steps: `06-runbook.md` §10.
- Alertmanager keeps no state over a restart, so an alert still firing after the reboot (JobFailed counts Jobs of
  the last hour) was emailed again.
- The 09:00 scheduled generator run on 23 Dec failed: it started while the server was still starting.
- A pod `rabbitmq-import-definitions-…` left in Error by the 22 Dec rebuild (its retry Completed); harmless.
- Two faults in booking-svc, fixed the same day (below): the seat map answered 500 instead of 503 while
  PostgreSQL was down (test 2), and both booking-svc pods sent the same outbox rows (test 3: 38 messages for 20
  bookings; notification-svc dropped the copies by `eventId`, so no extra e-ticket was sent).

Fixed and re-tested (23 Dec 16:43–16:54, PROD, #664523): `booking-svc:4d42bf1` released through Jenkins build #61
and the canary (ADR-073 for the outbox; the seat map now answers 503 `DEPENDENCY_UNAVAILABLE` when PostgreSQL or
Redis is down).

| Re-test | Before the fix | After the fix |
|---|---|---|
| Delete `postgres-0` with the probe on the seat map | 18.3 s: 11 × 500, 3 × 503 | 19.2 s (16:47:54 → 16:48:14): 13 × 503, 0 × 500; new pod ready after 13 s |
| Bookings with both booking-svc pods running the relay | the same rows sent by both pods | `fx-outbox-2`: 5 `event published` lines from the two pods, 0 event IDs sent twice, 5 rows published, 0 waiting |

How to repeat (PROD shell, `k` = `sudo k3s kubectl`; laptop for the reboot):

```bash
# 1  delete one app pod
k -n matinee delete $(k -n matinee get pods -l app.kubernetes.io/name=booking-svc -o name | head -1) --wait=false
# 2  kill PostgreSQL while bookings are made
k -n data delete pod postgres-0 --wait=false; k -n matinee create job --from=cronjob/data-generator ft-pg-1
# 3  stop notification-svc: 06-runbook.md §10, then make bookings
k -n matinee create job --from=cronjob/data-generator ft-notif-1
# 4  kill RabbitMQ while bookings are made
k -n data delete pod rabbitmq-0 --wait=false; k -n matinee create job --from=cronjob/data-generator ft-rabbit-1
# 5  reboot (laptop)
aws ec2 reboot-instances --region us-east-1 --instance-ids i-0f1473b1be016485e
```

Checks used after each test:

```bash
k -n argocd get applications                       # all Synced, Healthy
k -n data exec postgres-0 -- psql -U postgres -d bookings -tAc \
  "select (select count(*) from bookings where status='CONFIRMED'), (select count(*) from outbox where published_at is null)"
k -n data exec rabbitmq-0 -- rabbitmqctl -q list_queues name messages_ready messages_unacknowledged
k -n matinee logs -l app.kubernetes.io/name=notification-svc --tail=-1 | grep -c 'e-ticket (log delivery)'
```

### 3.2 Restore drills (22 Dec 2026, PROD, #661187)

Times are UTC (Asia/Dhaka = UTC + 6), as in the Job and PostgreSQL logs. Before each drill a backup was taken by
hand (§1.3), so the loss could be counted against a known point.

| Drill | What was done | Timeline (UTC) | Time | Data |
|---|---|---|---|---|
| 1 One database | Backup `backup-pre-drill1` at 03:32 (newest booking 03:30:26). `DROP DATABASE bookings WITH (FORCE)`; "My bookings" showed the error page. Job `restore-bookings` with `STORES=bookings` (§1.4) | drop 03:39:29; Job created 03:41:20, Complete 03:41:56 | **36 s** for the Job; 2 min 27 s outage from the drop to the data back, operator included | 474 bookings, 1112 seats, 454 outbox rows restored; 474 bookings before and after, same newest time: **0 lost**. The test user's 2 bookings shown again |
| 2 Full rebuild | Backup `backup-pre-drill2` at 08:04:53 (newest booking 08:00:27). `terraform destroy` of the five targets, `terraform apply` (§2.1). Job `restore-drill2`, all four stores | destroy 08:14; apply done 08:19 (21 destroyed, 21 added, new server `i-0f1473b1be016485e`); Job 08:26:40 → 08:27:32 (52 s); all 19 Applications Synced + Healthy 08:29:21 | **About 15 min**, at most 15 min 21 s, from the destroy to everything Healthy with the data back | 115 users; 514 bookings, 1204 seats, 493 outbox rows; 514 payments; catalog 218 documents (6 movies, 3 halls, 209 shows): the same as before, **0 lost** |

Where drill 2's 15 min went: destroy and apply about 5 min; new server, k3s, Argo CD and the data stores up about
7.5 min (to the restore start); restore 52 s; the remaining Applications Healthy 1 min 49 s later. The only hand
steps were the two Terraform commands and the restore command. The 08:30 data generator run then made bookings on
the restored data (116 users, 519 bookings, 519 payments), and the test user's 2 bookings were shown on the new
public IP.

Earlier rebuilds without data: 11 Dec (#661156) 12 min 07 s for the whole stack, 26 min 31 s for the server alone.

Found:

- Drill 1 was the first real run of the `download` step (DEV has no S3); it worked the first time.
- A restore drops the database first, so its service fails from the drop to the end of the restore. In drill 1
  most of the 2 min 27 s was the operator typing the command; the Job itself took 36 s.
- Prometheus and Grafana history start again after a rebuild, so the 7-day SLO windows restart (22 Dec).
- The instance ID and the public IP change with a rebuild; the SSM command and the probe need the new values.

### 3.3 Measured against the targets

| Target | Measured | Met |
|---|---|---|
| RTO ≤ 30 min for a full rebuild | about 15 min, at most 15 min 21 s (drill 2) | yes |
| RPO ≤ 24 h | daily backup at 18:30 on working days, so at most 24 h of data on a working day (the server is off between, so nothing is written at weekends and on holidays); 0 rows lost against the backup in both drills | yes |
| One database restored | 36 s for the Job, 2 min 27 s outage with the operator (drill 1) | — |
| Failures do not lose bookings | no booking lost in any test (§3.1) | yes |

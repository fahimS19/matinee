# Matinee — Operations Runbook

How to run the platform day to day. Architecture and decisions: `ARCHITECTURE.md`, `adr/`.

Sections 1–8 are written with #661197 (access, start/stop, public IP, deploy and roll back, rebuild,
dashboards and logs, alerts, service level, secret rotation). Section 9 is written with #661194, section 10 with #661188, section 11 with #664523.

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

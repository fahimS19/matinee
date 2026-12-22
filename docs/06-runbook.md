# Matinee — Operations Runbook

How to run the platform day to day. Architecture and decisions: `ARCHITECTURE.md`, `adr/`.

Sections 1–8 are written with #661197 (access, start/stop, public IP, deploy and roll back, rebuild,
dashboards and logs, alerts, service level, secret rotation). Section 9 is written with #661194.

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

# Databricks bundle: the daily report

Databricks Asset Bundle for the second half of the data flow (ADR-025, #661181). The export job
(`data/export`) puts one day's files into the volume and starts the job `matinee-daily` with
`date=YYYY-MM-DD`; this bundle defines everything after that, as code.

```text
/Volumes/workspace/matinee/landing/{bookings,shows,manifest}/date=D/…
  └─ bronze  (bronze.py)  rows as loaded, all text; REPLACE WHERE export_date = D
       └─ silver (silver.py) 14 checks → data_checks; any failure stops here
                             MERGE on booking_id / show_id into typed tables
            └─ gold (gold.py)  full rebuild from silver:
                 gold_daily_movie_sales · gold_daily_show_occupancy · gold_daily_kpis
                   └─ AI/BI dashboard "Matinee daily bookings"
job failure → email to alert_email (which run, which task, the error text with the day)
```

| File | What it defines |
| --- | --- |
| `databricks.yml` | Bundle `matinee`, variables (`catalog` = `workspace`, `schema` = `matinee`, `alert_email`, `warehouse_id` looked up by name), target `prod` with the workspace host |
| `resources/storage.yml` | Schema `workspace.matinee`, managed volume `landing` |
| `resources/job.yml` | Job `matinee-daily`: parameters `date`, `catalog`, `schema`; tasks bronze → silver → gold on serverless compute; one run at a time; failure email |
| `resources/dashboard.yml` | Dashboard from `src/matinee_daily.lvdash.json` on the Serverless Starter Warehouse |
| `src/*.py` | The three notebooks (Databricks "source" format: plain Python, cells split by `# COMMAND ----------`) |

## Tables (all in `workspace.matinee`)

| Table | Content | Written by |
| --- | --- | --- |
| `bronze_bookings`, `bronze_shows` | CSV columns as text + `export_date`, `source_file`, `loaded_at` | bronze, per day |
| `bronze_manifests` | The export's counts and sums per day | bronze, per day |
| `data_checks` | `export_date, check_name, passed, detail, checked_at`: one row per check per day | silver, per day |
| `silver_bookings` | Typed, one row per `booking_id` (latest state; `updated_at` decides) | silver, MERGE |
| `silver_shows` | Typed, one row per `show_id` | silver, MERGE |
| `gold_daily_movie_sales` | Per sales day (Dhaka) and movie: bookings, tickets, revenue (confirmed only) | gold, rebuilt |
| `gold_daily_show_occupancy` | Per show: capacity, seats sold, `occupancy_pct` | gold, rebuilt |
| `gold_daily_kpis` | Per day: bookings, confirmed / failed / pending, tickets, revenue, `confirmed_pct` | gold, rebuilt |

Checks (silver): bookings not empty (or the manifest says 0: recorded as the reason); bookings and
shows row counts and sums equal the manifest; no duplicate `booking_id` / `show_id`; required fields
present; seats, amount and capacity > 0, price ≥ 0; status in `PENDING`, `CONFIRMED`, `FAILED`;
times readable and not in the future; every booking's `updated_at` is on the export day.

Re-run / backfill: run the job (or the export) with any past `date`. Bronze replaces that day, the
MERGE updates rows only with a newer `updated_at`, gold is rebuilt, so the result is the same however
often it runs. Rebuild from raw: drop the silver and gold tables and run the job once per day in
order (proven 22 Dec, #661194; steps in `docs/06-runbook.md` §9.5).

## Deploy

Needs the Databricks CLI (v1.30.0 on the laptop) and a login:

```powershell
databricks auth login --profile dbc-2c9a16a8-794f
cd data/databricks
$env:BUNDLE_VAR_alert_email = "<the alert address>"   # not in Git
databricks bundle validate -p dbc-2c9a16a8-794f
databricks bundle deploy -p dbc-2c9a16a8-794f
databricks bundle summary -p dbc-2c9a16a8-794f
```

The export job reaches Databricks with a personal access token stored in SSM
`/trainee-30246/matinee/databricks-token` (never in Git): create it under Settings → Developer →
Access tokens, then on the laptop `aws ssm put-parameter --overwrite --type SecureString` (runbook).

Run once by hand, for a day whose files are in the volume:

```powershell
databricks bundle run matinee_daily -p dbc-2c9a16a8-794f --params date=2026-12-18
```

`bundle run` needs `BUNDLE_VAR_alert_email` set. Without it, start the job by id (find it with
`databricks jobs list`); in Git Bash put `MSYS_NO_PATHCONV=1` in front:

```powershell
databricks jobs run-now -p dbc-2c9a16a8-794f --json '{"job_id": <id>, "job_parameters": {"date": "2026-12-18"}}'
```

Proven 22 Dec (#661193): a file with a negative amount fails silver and leaves gold untouched (failure
email sent); running the same day twice gives identical silver and gold; a past day is backfilled by the
export with `EXPORT_DATE`.

Lint: `ruff check .` and `ruff format --check .` (rules in `ruff.toml`). The notebooks run only on
Databricks, so there are no local unit tests; the job run and `data_checks` are the test.

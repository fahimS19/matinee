# data-export

The daily export of the data flow (ADR-025, ADR-065, #661180). Once per working day it
takes the day's new and changed bookings and the day's shows, keeps them as raw CSV files,
sends them to Databricks and starts the Databricks job (`data/databricks`).

```text
Postgres bookings (etl_reader, read-only) ─┐
catalog-svc GET /api/catalog/shows?date= ──┴─> 3 files ─> S3 data-raw (only if new)
                                                        └> Databricks volume ─> run-now matinee-daily date=…
```

| What | How |
| --- | --- |
| Day | `EXPORT_DATE` (`YYYY-MM-DD`), empty = today. A day is a **Dhaka** day, the same rule as catalog-svc: `2026-12-18` = `[2026-12-17T18:00Z, 2026-12-18T18:00Z)` |
| Bookings | `updated_at` in that window (created or changed that day), ordered by `updated_at, id`, in a read-only transaction. User ids only, no names or emails; no card data exists |
| Shows | All shows of that day from catalog-svc, with `capacity` |
| Files | `bookings/date=D/bookings.csv`, `shows/date=D/shows.csv`, `manifest/date=D/manifest.json` (rows and sums; written last). UTF-8, header line, `\n`, times in UTC (`…Z`) |
| Raw (PROD) | `s3://trainee-30246-matinee-s3-data-raw/<key>`, written with `IfNoneMatch: *`: S3 itself refuses to replace a file, so raw data is never edited. Access through `role-export`, assumed from the server's role (ADR-031) |
| Raw (DEV) | `LOCAL_DIR` inside the pod (an `emptyDir`); nothing leaves the VM (ADR-065) |
| Databricks (PROD) | The three files to `DATABRICKS_VOLUME/<key>` (Files API, overwrite), then the job `DATABRICKS_JOB_NAME` is started with `date`. The token is read from SSM with `role-export` and never logged |
| Failure | Exit 1 and an `export failed` log line; the Job fails, and the Prometheus rule `JobFailed` emails by SNS. The Databricks job is started only after every file is sent |
| Re-run | Safe at any time. Raw files that exist are kept (`kept` in the summary, a warning per file); the volume gets this run's files and the job runs again (its MERGE makes that idempotent) |

Known limit: a booking that changes after the 18:00 export on the same day (rare: the generator
stops at 17:30 and the server at 19:00) is in the next export only if it changes again. A
re-run of that date sends it to Databricks, but S3 keeps the first export.

## Configuration (environment only)

| Variable | Default | Meaning |
| --- | --- | --- |
| `EXPORT_DATE` | today (Dhaka) | Day to export; not in the future |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` | —, `5432`, `bookings`, `etl_reader` | Postgres |
| `ETL_READER_DB_PASSWORD` | — (required) | From Secret `data-export-db` |
| `CATALOG_URL` | — (required) | `http://catalog-svc:8080` |
| `RAW_TARGET` | `local` | `local` (DEV) or `s3` (PROD) |
| `LOCAL_DIR` | `/tmp/export` | Folder for `RAW_TARGET=local` |
| `S3_BUCKET`, `EXPORT_ROLE_ARN`, `AWS_REGION` | —, —, `us-east-1` | Needed for `s3` |
| `DATABRICKS_ENABLED` | `false` | `true` needs `RAW_TARGET=s3` and the four below |
| `DATABRICKS_HOST` | — | `https://dbc-2c9a16a8-794f.cloud.databricks.com` |
| `DATABRICKS_TOKEN_PARAMETER` | — | `/trainee-30246/matinee/databricks-token` |
| `DATABRICKS_VOLUME` | — | `/Volumes/workspace/matinee/landing` |
| `DATABRICKS_JOB_NAME` | — | `matinee-daily` |
| `LOG_LEVEL` | `info` | JSON logs on stdout |

## Tests and lint

```powershell
cd data/export
py -3.14 -m venv .venv
.venv\Scripts\pip install -c constraints.txt -e ".[dev]"
.venv\Scripts\ruff check .
.venv\Scripts\ruff format --check .
.venv\Scripts\python -m pytest
```

The unit tests use fakes for Postgres, catalog-svc, S3 and Databricks; boto3 and psycopg are
imported only where the real clients are made.

## Run locally (against the compose stack)

Copy `.env.example` to `.env`, set the etl_reader password from the root `.env`, load it into the
shell and run `.venv\Scripts\python -m data_export`. The files appear in `./out` (git-ignored).

## Kubernetes

`deploy/apps/data-export`: CronJob `data-export`, `0 18 * * 1-5` Asia/Dhaka, `concurrencyPolicy: Forbid`,
`backoffLimit: 2`, 15 min deadline, non-root, read-only root file system, `/tmp` as `emptyDir`.
DEV: `suspend: true`, `RAW_TARGET=local`. PROD: S3 + Databricks.

Manual run on the server (`k` = `k3s kubectl`):

```bash
# today
k -n matinee create job --from=cronjob/data-export export-manual-1
k -n matinee logs -f job/export-manual-1
# a past day (backfill): the same Job with EXPORT_DATE set; env overrides the ConfigMap value
k -n matinee create job --from=cronjob/data-export export-2026-12-17 --dry-run=client -o yaml \
  | k set env --local -f - EXPORT_DATE=2026-12-17 -o yaml | k apply -f -
```

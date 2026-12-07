# ADR-025 Data flow: export job → S3 raw → Databricks (push)

- **Problem:** Must-have 8 with Databricks Free Edition, which can't pull from S3.
- **Options:** In-cluster ETL; Databricks pulling S3 (not possible); push from the platform.
- **Decision:** `data-export` CronJob at 17:30: incremental bookings (by `updated_at`) + shows with capacity → CSV in `s3://…-s3-data-raw/<entity>/date=YYYY-MM-DD/` → Databricks volume → `run-now` with the date. Bronze → silver (MERGE, checks) → gold → AI/BI dashboard. Asset Bundle as code. Runs from PROD; DEV writes to MinIO only.
- **Why:** Follows the data guideline; raw kept immutably; date parameter enables safe re-runs and backfills.
- **Consequences:** Depends on Free Edition quotas; path tested in week 1.

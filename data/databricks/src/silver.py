# Databricks notebook source
# Silver: check one day's bronze rows, then merge them into typed tables.
# Every check result is stored in data_checks (the evidence). If any check
# fails, this task fails before the MERGE: silver and gold keep the last good
# state, and the job's failure email names the day and the failed checks.

import re
from datetime import date

dbutils.widgets.text("date", "")  # noqa: F821 - dbutils/spark exist in a Databricks notebook
dbutils.widgets.text("catalog", "workspace")  # noqa: F821
dbutils.widgets.text("schema", "matinee")  # noqa: F821

raw_date = dbutils.widgets.get("date")  # noqa: F821
try:
    day = date.fromisoformat(raw_date).isoformat()
except ValueError:
    raise ValueError(f"job parameter 'date' must be YYYY-MM-DD, got {raw_date!r}") from None
catalog = dbutils.widgets.get("catalog")  # noqa: F821
schema = dbutils.widgets.get("schema")  # noqa: F821
for name in (catalog, schema):
    if not re.fullmatch(r"[a-z0-9_]+", name):
        raise ValueError(f"bad catalog or schema name {name!r}")
ns = f"{catalog}.{schema}"

# The export writes UTC times ("...Z"); keep the session in UTC so casts and
# from_utc_timestamp(..., 'Asia/Dhaka') mean what they say.
spark.conf.set("spark.sql.session.timeZone", "UTC")  # noqa: F821

# COMMAND ----------

manifest = spark.sql(  # noqa: F821
    f"SELECT * FROM {ns}.bronze_manifests WHERE export_date = DATE'{day}'"
).first()
if manifest is None:
    raise ValueError(f"no manifest loaded for {day}: run bronze first")

b = spark.sql(  # noqa: F821
    f"""SELECT
    count(*) AS n_rows,
    count(DISTINCT booking_id) AS n_ids,
    coalesce(sum(try_cast(amount_cents AS BIGINT)), 0) AS amount_sum,
    count_if(booking_id IS NULL OR user_id IS NULL OR show_id IS NULL OR movie_id IS NULL
             OR seat_count IS NULL OR amount_cents IS NULL OR currency IS NULL
             OR status IS NULL OR created_at IS NULL OR updated_at IS NULL) AS missing,
    count_if(coalesce(try_cast(seat_count AS INT), 0) <= 0
             OR coalesce(try_cast(amount_cents AS BIGINT), 0) <= 0) AS bad_numbers,
    count_if(status NOT IN ('PENDING', 'CONFIRMED', 'FAILED')) AS bad_status,
    count_if(try_cast(created_at AS TIMESTAMP) IS NULL
             OR try_cast(updated_at AS TIMESTAMP) IS NULL) AS bad_times,
    count_if(try_cast(created_at AS TIMESTAMP) > current_timestamp() + INTERVAL 5 MINUTES
             OR try_cast(updated_at AS TIMESTAMP) > current_timestamp() + INTERVAL 5 MINUTES)
             AS future_times,
    count_if(to_date(from_utc_timestamp(try_cast(updated_at AS TIMESTAMP), 'Asia/Dhaka'))
             <> DATE'{day}') AS outside_day
    FROM {ns}.bronze_bookings WHERE export_date = DATE'{day}'"""
).first()

s = spark.sql(  # noqa: F821
    f"""SELECT
    count(*) AS n_rows,
    count(DISTINCT show_id) AS n_ids,
    coalesce(sum(try_cast(capacity AS BIGINT)), 0) AS capacity_sum,
    count_if(show_id IS NULL OR movie_id IS NULL OR starts_at IS NULL
             OR try_cast(starts_at AS TIMESTAMP) IS NULL) AS missing,
    count_if(coalesce(try_cast(capacity AS INT), 0) <= 0
             OR coalesce(try_cast(price_cents AS BIGINT), -1) < 0) AS bad_numbers
    FROM {ns}.bronze_shows WHERE export_date = DATE'{day}'"""
).first()

# (check, passed, detail)
checks = [
    (
        "bookings_not_empty",
        b.n_rows > 0 or manifest.bookings_rows == 0,
        "rows loaded" if b.n_rows > 0 else "no bookings changed that day (the manifest says 0)",
    ),
    (
        "bookings_rows_match_manifest",
        b.n_rows == manifest.bookings_rows,
        f"loaded {b.n_rows}, manifest {manifest.bookings_rows}",
    ),
    (
        "bookings_amount_matches_manifest",
        b.amount_sum == manifest.bookings_amount_cents_sum,
        f"loaded {b.amount_sum}, manifest {manifest.bookings_amount_cents_sum}",
    ),
    ("no_duplicate_booking_id", b.n_rows == b.n_ids, f"{b.n_rows - b.n_ids} duplicates"),
    ("bookings_required_fields", b.missing == 0, f"{b.missing} rows with a missing field"),
    (
        "bookings_sensible_numbers",
        b.bad_numbers == 0,
        f"{b.bad_numbers} rows with seats/amount <= 0",
    ),
    ("bookings_known_status", b.bad_status == 0, f"{b.bad_status} rows with an unknown status"),
    (
        "bookings_valid_times",
        b.bad_times == 0 and b.future_times == 0,
        f"{b.bad_times} unreadable, {b.future_times} in the future",
    ),
    (
        "bookings_updated_on_export_day",
        b.outside_day == 0,
        f"{b.outside_day} rows from another day",
    ),
    (
        "shows_rows_match_manifest",
        s.n_rows == manifest.shows_rows,
        f"loaded {s.n_rows}, manifest {manifest.shows_rows}",
    ),
    (
        "shows_capacity_matches_manifest",
        s.capacity_sum == manifest.shows_capacity_sum,
        f"loaded {s.capacity_sum}, manifest {manifest.shows_capacity_sum}",
    ),
    ("no_duplicate_show_id", s.n_rows == s.n_ids, f"{s.n_rows - s.n_ids} duplicates"),
    ("shows_required_fields", s.missing == 0, f"{s.missing} rows with a missing field"),
    (
        "shows_sensible_numbers",
        s.bad_numbers == 0,
        f"{s.bad_numbers} rows with capacity/price wrong",
    ),
]

spark.sql(  # noqa: F821
    f"""CREATE TABLE IF NOT EXISTS {ns}.data_checks
    (export_date DATE, check_name STRING, passed BOOLEAN, detail STRING, checked_at TIMESTAMP)"""
)
spark.createDataFrame(  # noqa: F821
    [(c, p, d) for c, p, d in checks], "check_name STRING, passed BOOLEAN, detail STRING"
).createOrReplaceTempView("checks_today")
spark.sql(  # noqa: F821
    f"""INSERT INTO {ns}.data_checks REPLACE WHERE export_date = DATE'{day}'
    SELECT DATE'{day}', check_name, passed, detail, current_timestamp() FROM checks_today"""
)

failed = [f"{c} ({d})" for c, p, d in checks if not p]
if failed:
    raise ValueError(f"data checks failed for {day}: " + "; ".join(failed))

# COMMAND ----------

spark.sql(  # noqa: F821
    f"""CREATE TABLE IF NOT EXISTS {ns}.silver_bookings (
    booking_id STRING, user_id STRING, show_id STRING, movie_id STRING, movie_title STRING,
    show_starts_at TIMESTAMP, seat_count INT, amount_cents BIGINT, currency STRING,
    status STRING, payment_id STRING, created_at TIMESTAMP, updated_at TIMESTAMP,
    export_date DATE)"""
)
# MERGE on the business key: a booking seen again (e.g. PENDING one day,
# CONFIRMED the next) is updated, never added twice. "s.updated_at >=" keeps
# the newest state when an older day is re-run (backfill).
spark.sql(  # noqa: F821
    f"""MERGE INTO {ns}.silver_bookings AS t
    USING (
      SELECT booking_id, user_id, show_id, movie_id, movie_title,
        CAST(show_starts_at AS TIMESTAMP) AS show_starts_at, CAST(seat_count AS INT) AS seat_count,
        CAST(amount_cents AS BIGINT) AS amount_cents, currency, status, payment_id,
        CAST(created_at AS TIMESTAMP) AS created_at, CAST(updated_at AS TIMESTAMP) AS updated_at,
        export_date
      FROM {ns}.bronze_bookings WHERE export_date = DATE'{day}'
    ) AS s
    ON t.booking_id = s.booking_id
    WHEN MATCHED AND s.updated_at >= t.updated_at THEN UPDATE SET *
    WHEN NOT MATCHED THEN INSERT *"""
)

spark.sql(  # noqa: F821
    f"""CREATE TABLE IF NOT EXISTS {ns}.silver_shows (
    show_id STRING, movie_id STRING, movie_title STRING, hall_id STRING, starts_at TIMESTAMP,
    price_cents BIGINT, currency STRING, capacity INT, export_date DATE)"""
)
spark.sql(  # noqa: F821
    f"""MERGE INTO {ns}.silver_shows AS t
    USING (
      SELECT show_id, movie_id, movie_title, hall_id, CAST(starts_at AS TIMESTAMP) AS starts_at,
        CAST(price_cents AS BIGINT) AS price_cents, currency, CAST(capacity AS INT) AS capacity,
        export_date
      FROM {ns}.bronze_shows WHERE export_date = DATE'{day}'
    ) AS s
    ON t.show_id = s.show_id
    WHEN MATCHED THEN UPDATE SET *
    WHEN NOT MATCHED THEN INSERT *"""
)

print(f"silver {day}: {len(checks)} checks passed; {b.n_rows} bookings and {s.n_rows} shows merged")

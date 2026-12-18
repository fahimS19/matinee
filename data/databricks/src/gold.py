# Databricks notebook source
# Gold: the report tables, rebuilt in full from silver on every run. The data
# is small (hundreds of rows a day), so a full rebuild is fast and always
# matches silver, also after a backfill of an older day. Days are Dhaka days.

import re

dbutils.widgets.text("date", "")  # noqa: F821 - dbutils/spark exist in a Databricks notebook
dbutils.widgets.text("catalog", "workspace")  # noqa: F821
dbutils.widgets.text("schema", "matinee")  # noqa: F821

catalog = dbutils.widgets.get("catalog")  # noqa: F821
schema = dbutils.widgets.get("schema")  # noqa: F821
for name in (catalog, schema):
    if not re.fullmatch(r"[a-z0-9_]+", name):
        raise ValueError(f"bad catalog or schema name {name!r}")
ns = f"{catalog}.{schema}"
spark.conf.set("spark.sql.session.timeZone", "UTC")  # noqa: F821

# COMMAND ----------

# Tickets and revenue per movie per sales day (confirmed bookings only).
spark.sql(  # noqa: F821
    f"""CREATE OR REPLACE TABLE {ns}.gold_daily_movie_sales AS
    SELECT to_date(from_utc_timestamp(created_at, 'Asia/Dhaka')) AS sales_date,
      movie_id, max(movie_title) AS movie_title, currency,
      count(*) AS bookings, sum(seat_count) AS tickets,
      CAST(sum(amount_cents) / 100 AS DECIMAL(18, 2)) AS revenue
    FROM {ns}.silver_bookings
    WHERE status = 'CONFIRMED'
    GROUP BY sales_date, movie_id, currency"""
)

# Sold seats / capacity per show, for every exported show (also unsold ones).
spark.sql(  # noqa: F821
    f"""CREATE OR REPLACE TABLE {ns}.gold_daily_show_occupancy AS
    SELECT show_date, show_id, movie_id, movie_title, hall_id, starts_at, capacity, seats_sold,
      round(100 * seats_sold / capacity, 1) AS occupancy_pct
    FROM (
      SELECT to_date(from_utc_timestamp(s.starts_at, 'Asia/Dhaka')) AS show_date,
        s.show_id, s.movie_id, s.movie_title, s.hall_id, s.starts_at, s.capacity,
        coalesce(sum(b.seat_count) FILTER (WHERE b.status = 'CONFIRMED'), 0) AS seats_sold
      FROM {ns}.silver_shows AS s
      LEFT JOIN {ns}.silver_bookings AS b ON b.show_id = s.show_id
      GROUP BY ALL
    )"""
)

# One row per day: how many bookings were made and how they ended.
spark.sql(  # noqa: F821
    f"""CREATE OR REPLACE TABLE {ns}.gold_daily_kpis AS
    SELECT to_date(from_utc_timestamp(created_at, 'Asia/Dhaka')) AS day,
      count(*) AS bookings,
      count_if(status = 'CONFIRMED') AS confirmed,
      count_if(status = 'FAILED') AS failed,
      count_if(status = 'PENDING') AS pending,
      coalesce(sum(seat_count) FILTER (WHERE status = 'CONFIRMED'), 0) AS tickets_sold,
      CAST(coalesce(sum(amount_cents) FILTER (WHERE status = 'CONFIRMED'), 0) / 100
        AS DECIMAL(18, 2)) AS revenue,
      round(100 * count_if(status = 'CONFIRMED') / count(*), 1) AS confirmed_pct
    FROM {ns}.silver_bookings
    GROUP BY day"""
)

for table in ("gold_daily_movie_sales", "gold_daily_show_occupancy", "gold_daily_kpis"):
    n = spark.sql(f"SELECT count(*) AS n FROM {ns}.{table}").first()["n"]  # noqa: F821
    print(f"{table}: {n} rows")

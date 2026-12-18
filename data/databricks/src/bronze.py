# Databricks notebook source
# Bronze: one day's raw files from the landing volume, loaded as they are.
# Every CSV column stays text (types are fixed in silver), plus the export day,
# the file it came from and when it was loaded. Re-running a date replaces that
# date only (INSERT ... REPLACE WHERE), so a re-run never doubles rows.

import json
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
landing = f"/Volumes/{catalog}/{schema}/landing"

# The same columns, in the same order, as data/export writes them.
BOOKING_COLUMNS = (
    "booking_id user_id show_id movie_id movie_title show_starts_at seat_count "
    "amount_cents currency status payment_id created_at updated_at"
).split()
SHOW_COLUMNS = (
    "show_id movie_id movie_title hall_id starts_at price_cents currency capacity".split()
)

# COMMAND ----------


def load_csv(table: str, entity: str, columns: list[str]) -> int:
    path = f"{landing}/{entity}/date={day}/{entity}.csv"
    text_columns = ", ".join(f"{c} STRING" for c in columns)
    spark.sql(  # noqa: F821
        f"CREATE TABLE IF NOT EXISTS {ns}.{table} "
        f"({text_columns}, export_date DATE, source_file STRING, loaded_at TIMESTAMP)"
    )
    # A missing file fails here with "path does not exist": the export did not run.
    spark.sql(  # noqa: F821
        f"""INSERT INTO {ns}.{table} REPLACE WHERE export_date = DATE'{day}'
        SELECT {", ".join(columns)}, DATE'{day}', '{path}', current_timestamp()
        FROM read_files('{path}', format => 'csv', header => true, schema => '{text_columns}')"""
    )
    return spark.sql(  # noqa: F821
        f"SELECT count(*) AS n FROM {ns}.{table} WHERE export_date = DATE'{day}'"
    ).first()["n"]


bookings = load_csv("bronze_bookings", "bookings", BOOKING_COLUMNS)
shows = load_csv("bronze_shows", "shows", SHOW_COLUMNS)

# COMMAND ----------

# The manifest: what the export says it sent (rows and sums). Silver compares.
manifest = json.loads(dbutils.fs.head(f"{landing}/manifest/date={day}/manifest.json"))  # noqa: F821
if manifest["date"] != day:
    raise ValueError(f"manifest is for {manifest['date']}, not {day}")

spark.sql(  # noqa: F821
    f"""CREATE TABLE IF NOT EXISTS {ns}.bronze_manifests (
    export_date DATE, exported_at STRING, bookings_rows BIGINT, bookings_amount_cents_sum BIGINT,
    shows_rows BIGINT, shows_capacity_sum BIGINT, loaded_at TIMESTAMP)"""
)
spark.sql(  # noqa: F821
    f"""INSERT INTO {ns}.bronze_manifests REPLACE WHERE export_date = DATE'{day}'
    SELECT DATE'{day}', :exported_at, :b_rows, :b_sum, :s_rows, :s_cap, current_timestamp()""",
    args={
        "exported_at": manifest["exported_at"],
        "b_rows": manifest["bookings"]["rows"],
        "b_sum": manifest["bookings"]["amount_cents_sum"],
        "s_rows": manifest["shows"]["rows"],
        "s_cap": manifest["shows"]["capacity_sum"],
    },
)

print(f"bronze {day}: {bookings} bookings, {shows} shows, manifest {manifest}")

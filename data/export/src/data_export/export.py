"""The export itself: one day's bookings and shows as CSV files plus a manifest.

Pure functions and small interfaces only; the real database, catalog, S3 and
Databricks clients are in sources.py and sinks.py, so the tests use fakes.
"""

import csv
import io
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Protocol

from data_export.config import DHAKA

logger = logging.getLogger("data_export")

# Column order of the CSV files. The Databricks bronze step reads them by name.
BOOKING_COLUMNS = [
    "booking_id",
    "user_id",
    "show_id",
    "movie_id",
    "movie_title",
    "show_starts_at",
    "seat_count",
    "amount_cents",
    "currency",
    "status",
    "payment_id",
    "created_at",
    "updated_at",
]
SHOW_COLUMNS = [
    "show_id",
    "movie_id",
    "movie_title",
    "hall_id",
    "starts_at",
    "price_cents",
    "currency",
    "capacity",
]


def day_window(day: date) -> tuple[datetime, datetime]:
    """[start, end) of a Dhaka calendar day, in UTC: 2026-12-18 = [12-17 18:00Z, 12-18 18:00Z)."""
    start = datetime.combine(day, time(0, 0), DHAKA)
    return start.astimezone(UTC), (start + timedelta(days=1)).astimezone(UTC)


def utc_text(value: datetime) -> str:
    """2026-12-18T05:20:43.123456Z: always UTC, always microseconds, so files compare."""
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def booking_row(row: dict[str, Any]) -> dict[str, Any]:
    """A bookings table row (column names as in schema.sql) → one CSV row."""
    return {
        "booking_id": str(row["id"]),
        "user_id": str(row["user_id"]),
        "show_id": row["show_id"],
        "movie_id": row["movie_id"],
        "movie_title": row["movie_title"],
        "show_starts_at": utc_text(row["show_starts_at"]),
        "seat_count": row["seat_count"],
        "amount_cents": row["amount_cents"],
        "currency": row["currency"],
        "status": row["status"],
        "payment_id": row["payment_id"] or "",
        "created_at": utc_text(row["created_at"]),
        "updated_at": utc_text(row["updated_at"]),
    }


def show_row(show: dict[str, Any]) -> dict[str, Any]:
    """A show from GET /api/catalog/shows?date= → one CSV row."""
    return {
        "show_id": show["id"],
        "movie_id": show["movieId"],
        "movie_title": show["movieTitle"],
        "hall_id": show["hallId"],
        "starts_at": show["startsAt"],
        "price_cents": show["priceCents"],
        "currency": show["currency"],
        "capacity": show["capacity"],
    }


def to_csv(columns: list[str], rows: list[dict[str, Any]]) -> bytes:
    """UTF-8 CSV with a header line and \\n line ends; quoting only where needed."""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


@dataclass(frozen=True)
class ExportFile:
    key: str  # path below the bucket / volume root, e.g. bookings/date=2026-12-18/bookings.csv
    body: bytes


def build_files(
    day: date, bookings: list[dict[str, Any]], shows: list[dict[str, Any]], now: datetime
) -> list[ExportFile]:
    """The day's three files. The manifest is last: it is written only after the data files,
    and the Databricks checks compare the loaded rows with its counts and sums."""
    manifest = {
        "date": day.isoformat(),
        "exported_at": utc_text(now),
        "bookings": {
            "rows": len(bookings),
            "amount_cents_sum": sum(int(b["amount_cents"]) for b in bookings),
        },
        "shows": {
            "rows": len(shows),
            "capacity_sum": sum(int(s["capacity"]) for s in shows),
        },
    }
    d = day.isoformat()
    return [
        ExportFile(f"bookings/date={d}/bookings.csv", to_csv(BOOKING_COLUMNS, bookings)),
        ExportFile(f"shows/date={d}/shows.csv", to_csv(SHOW_COLUMNS, shows)),
        # One line of JSON, so Databricks can read it with dbutils.fs.head.
        ExportFile(f"manifest/date={d}/manifest.json", json.dumps(manifest).encode("utf-8")),
    ]


class RawStore(Protocol):
    def put_new(self, key: str, body: bytes) -> bool:
        """Write key only if it does not exist yet. True = written, False = already there."""
        ...


class Databricks(Protocol):
    def upload(self, path: str, body: bytes) -> None: ...

    def run_job(self, job_name: str, day: date) -> int: ...


@dataclass
class Summary:
    date: str
    bookings: int = 0
    shows: int = 0
    written: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    databricks_run_id: int | None = None

    def as_fields(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "bookings": self.bookings,
            "shows": self.shows,
            "written": self.written,
            "kept": self.kept,
            "databricks_run_id": self.databricks_run_id,
        }


def run(
    day: date,
    read_bookings: Callable[[datetime, datetime], list[dict[str, Any]]],
    read_shows: Callable[[date], list[dict[str, Any]]],
    raw: RawStore,
    databricks: Databricks | None,
    volume: str,
    job_name: str,
    now: datetime,
) -> Summary:
    """Export one day: read → raw files (never overwritten) → volume → start the job.

    Any exception stops the run before the Databricks job starts, so a half-sent
    day is never processed; the CronJob's failed Job then raises JobFailed.
    """
    start, end = day_window(day)
    bookings = [booking_row(r) for r in read_bookings(start, end)]
    shows = [show_row(s) for s in read_shows(day)]
    files = build_files(day, bookings, shows, now)
    summary = Summary(date=day.isoformat(), bookings=len(bookings), shows=len(shows))

    for f in files:
        # Raw data is never edited (ADR-025): a re-run of the same date keeps the
        # first export and says so; Databricks still gets this run's files.
        if raw.put_new(f.key, f.body):
            summary.written.append(f.key)
        else:
            summary.kept.append(f.key)
            logger.warning("raw file already exists, kept as is", extra={"fields": {"key": f.key}})

    if databricks is not None:
        for f in files:
            databricks.upload(f"{volume}/{f.key}", f.body)
        summary.databricks_run_id = databricks.run_job(job_name, day)
    return summary

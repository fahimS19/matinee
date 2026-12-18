"""Where the data comes from: Postgres (read-only etl_reader) and catalog-svc."""

import json
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime
from typing import Any

from data_export import __version__
from data_export.config import Config
from data_export.export import BOOKING_COLUMNS

# booking_id in the CSV is the table's id column; everything else has the same name.
_DB_COLUMNS = ["id"] + BOOKING_COLUMNS[1:]

# Half-open window on updated_at, so a change at exactly 18:00Z belongs to one day only.
# Ordered so two exports of the same rows give byte-identical files.
BOOKINGS_SQL = (
    f"SELECT {', '.join(_DB_COLUMNS)} FROM bookings "
    "WHERE updated_at >= %(start)s AND updated_at < %(end)s "
    "ORDER BY updated_at, id"
)


def read_bookings(config: Config, start: datetime, end: datetime) -> list[dict[str, Any]]:
    """Bookings created or changed in [start, end). etl_reader can only SELECT."""
    import psycopg  # imported here so the unit tests do not need the driver
    from psycopg.rows import dict_row

    with psycopg.connect(
        host=config.db_host,
        port=config.db_port,
        dbname=config.db_name,
        user=config.db_user,
        password=config.db_password,
        connect_timeout=10,
        application_name="data-export",
        row_factory=dict_row,
    ) as conn:
        # A read-only transaction: even a wrong grant could not let this job write.
        conn.read_only = True
        return conn.execute(BOOKINGS_SQL, {"start": start, "end": end}).fetchall()


def read_shows(config: Config, day: date, opener=urllib.request.urlopen) -> list[dict[str, Any]]:
    """All shows of a Dhaka day with their capacity: GET /api/catalog/shows?date=."""
    url = f"{config.catalog_url}/api/catalog/shows?{urllib.parse.urlencode({'date': day})}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": f"matinee-data-export/{__version__}",
            "X-Request-ID": str(uuid.uuid4()),
        },
    )
    with opener(request, timeout=10) as response:
        shows = json.loads(response.read())
    if not isinstance(shows, list):
        raise ValueError(f"catalog-svc returned {type(shows).__name__}, expected a list")
    return shows

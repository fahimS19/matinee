import json
import uuid
from datetime import UTC, date, datetime

import pytest

from data_export.config import Config, ConfigError, from_env, today_in_dhaka
from data_export.export import build_files, day_window, run, to_csv
from data_export.sinks import DatabricksClient, LocalStore
from data_export.sources import BOOKINGS_SQL, read_shows

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)  # 18:00 in Dhaka
DAY = date(2026, 12, 18)

BASE_ENV = {
    "DB_HOST": "postgres",
    "ETL_READER_DB_PASSWORD": "x",
    "CATALOG_URL": "http://catalog-svc:8080/",
}


def db_booking(n: int, status: str = "CONFIRMED", amount: int = 50000) -> dict:
    t = datetime(2026, 12, 18, 4, n, tzinfo=UTC)
    return {
        "id": uuid.UUID(int=n),
        "user_id": uuid.UUID(int=100 + n),
        "show_id": "sh-2026-12-18-h1-1830",
        "movie_id": "mv-001",
        "movie_title": 'A, "quoted" title',
        "show_starts_at": datetime(2026, 12, 18, 12, 30, tzinfo=UTC),
        "seat_count": 2,
        "amount_cents": amount,
        "currency": "BDT",
        "status": status,
        "payment_id": None if status == "PENDING" else f"pay-{n}",
        "created_at": t,
        "updated_at": t,
    }


API_SHOW = {
    "id": "sh-2026-12-18-h1-1830",
    "movieId": "mv-001",
    "movieTitle": "Title",
    "hallId": "hall-1",
    "startsAt": "2026-12-18T12:30:00Z",
    "priceCents": 25000,
    "currency": "BDT",
    "layout": {"rows": 8, "seatsPerRow": 10},
    "capacity": 80,
}


# --- config -----------------------------------------------------------------


def test_config_defaults_to_today_in_dhaka():
    late = datetime(2026, 12, 18, 19, 0, tzinfo=UTC)  # already 19 Dec in Dhaka
    assert today_in_dhaka(late) == date(2026, 12, 19)
    config = from_env(BASE_ENV, late)
    assert config.export_date == date(2026, 12, 19)
    assert config.raw_target == "local"
    assert config.catalog_url == "http://catalog-svc:8080"


def test_config_date_parameter_and_future_date():
    assert from_env({**BASE_ENV, "EXPORT_DATE": "2026-12-04"}, NOW).export_date == date(2026, 12, 4)
    with pytest.raises(ConfigError, match="future"):
        from_env({**BASE_ENV, "EXPORT_DATE": "2026-12-19"}, NOW)
    with pytest.raises(ConfigError, match="YYYY-MM-DD"):
        from_env({**BASE_ENV, "EXPORT_DATE": "18.12.2026"}, NOW)


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"RAW_TARGET": "minio"}, "RAW_TARGET"),
        ({"RAW_TARGET": "s3"}, "S3_BUCKET"),
        ({"DATABRICKS_ENABLED": "yes"}, "true or false"),
        ({"DATABRICKS_ENABLED": "true"}, "RAW_TARGET=s3"),
        (
            {
                "RAW_TARGET": "s3",
                "S3_BUCKET": "b",
                "EXPORT_ROLE_ARN": "r",
                "DATABRICKS_ENABLED": "true",
            },
            "DATABRICKS_HOST",
        ),
    ],
)
def test_config_rejects_bad_combinations(extra, message):
    with pytest.raises(ConfigError, match=message):
        from_env({**BASE_ENV, **extra}, NOW)


def test_config_requires_password():
    env = dict(BASE_ENV)
    del env["ETL_READER_DB_PASSWORD"]
    with pytest.raises(ConfigError, match="ETL_READER_DB_PASSWORD"):
        from_env(env, NOW)


# --- export -----------------------------------------------------------------


def test_day_window_is_the_dhaka_day_in_utc():
    start, end = day_window(DAY)
    assert start == datetime(2026, 12, 17, 18, 0, tzinfo=UTC)
    assert end == datetime(2026, 12, 18, 18, 0, tzinfo=UTC)


def test_bookings_query_is_half_open_and_ordered():
    assert "updated_at >= %(start)s AND updated_at < %(end)s" in BOOKINGS_SQL
    assert BOOKINGS_SQL.startswith("SELECT id, user_id,")
    assert BOOKINGS_SQL.endswith("ORDER BY updated_at, id")


def test_to_csv_quotes_only_where_needed():
    body = to_csv(["a", "b"], [{"a": 'x, "y"', "b": 1}]).decode()
    assert body == 'a,b\n"x, ""y""",1\n'


def test_build_files_manifest_counts_and_sums():
    files = build_files(
        DAY, [{"amount_cents": 100}, {"amount_cents": 250}], [{"capacity": 80}], NOW
    )
    assert [f.key for f in files] == [
        "bookings/date=2026-12-18/bookings.csv",
        "shows/date=2026-12-18/shows.csv",
        "manifest/date=2026-12-18/manifest.json",
    ]
    manifest = json.loads(files[2].body)
    assert manifest == {
        "date": "2026-12-18",
        "exported_at": "2026-12-18T12:00:00.000000Z",
        "bookings": {"rows": 2, "amount_cents_sum": 350},
        "shows": {"rows": 1, "capacity_sum": 80},
    }
    assert b"\n" not in files[2].body  # one line, read by dbutils.fs.head


class FakeDatabricks:
    def __init__(self):
        self.uploads = []
        self.started = None

    def upload(self, path, body):
        self.uploads.append(path)

    def run_job(self, job_name, day):
        self.started = (job_name, day)
        return 42


def test_run_writes_raw_then_volume_then_starts_job(tmp_path):
    windows = []

    def read_bookings(start, end):
        windows.append((start, end))
        return [db_booking(1), db_booking(2, "FAILED", 30000), db_booking(3, "PENDING")]

    dbx = FakeDatabricks()
    summary = run(
        DAY,
        read_bookings,
        lambda d: [API_SHOW],
        LocalStore(str(tmp_path)),
        dbx,
        "/Volumes/workspace/matinee/landing",
        "matinee-daily",
        NOW,
    )

    assert windows == [day_window(DAY)]
    assert summary.bookings == 3 and summary.shows == 1
    assert len(summary.written) == 3 and summary.kept == []
    assert (
        dbx.uploads[0] == "/Volumes/workspace/matinee/landing/bookings/date=2026-12-18/bookings.csv"
    )
    assert dbx.started == ("matinee-daily", DAY)
    assert summary.databricks_run_id == 42

    lines = (tmp_path / "bookings" / "date=2026-12-18" / "bookings.csv").read_text().splitlines()
    assert lines[0].startswith("booking_id,user_id,show_id")
    assert lines[1].startswith("00000000-0000-0000-0000-000000000001,")
    assert '"A, ""quoted"" title"' in lines[1]
    assert lines[3].endswith(",2026-12-18T04:03:00.000000Z,2026-12-18T04:03:00.000000Z")
    assert ",PENDING,," in lines[3]  # no payment id yet → empty field
    manifest = json.loads((tmp_path / "manifest" / "date=2026-12-18" / "manifest.json").read_text())
    assert manifest["bookings"] == {"rows": 3, "amount_cents_sum": 130000}


def test_rerun_keeps_existing_raw_files(tmp_path):
    store = LocalStore(str(tmp_path))
    first = run(DAY, lambda s, e: [db_booking(1)], lambda d: [], store, None, "", "", NOW)
    second = run(
        DAY, lambda s, e: [db_booking(1), db_booking(2)], lambda d: [], store, None, "", "", NOW
    )
    assert len(first.written) == 3
    assert second.written == [] and len(second.kept) == 3
    csv_lines = (
        (tmp_path / "bookings" / "date=2026-12-18" / "bookings.csv").read_text().splitlines()
    )
    assert len(csv_lines) == 2  # still the first export: header + 1 booking


def test_failure_before_upload_never_starts_the_job(tmp_path):
    dbx = FakeDatabricks()

    def broken_catalog(day):
        raise ConnectionError("catalog-svc down")

    with pytest.raises(ConnectionError):
        run(DAY, lambda s, e: [], broken_catalog, LocalStore(str(tmp_path)), dbx, "/V", "j", NOW)
    assert dbx.uploads == [] and dbx.started is None


# --- HTTP clients -------------------------------------------------------------


class FakeResponse:
    def __init__(self, body: bytes):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_read_shows_calls_catalog_with_date_and_request_id():
    seen = []

    def opener(request, timeout):
        seen.append(request)
        return FakeResponse(json.dumps([API_SHOW]).encode())

    config = Config(
        export_date=DAY,
        db_host="",
        db_port=5432,
        db_name="",
        db_user="",
        db_password="",
        catalog_url="http://catalog-svc:8080",
        raw_target="local",
    )
    assert read_shows(config, DAY, opener) == [API_SHOW]
    assert seen[0].full_url == "http://catalog-svc:8080/api/catalog/shows?date=2026-12-18"
    assert seen[0].get_header("X-request-id")


def test_databricks_upload_and_run_now():
    calls = []

    def opener(request, timeout):
        calls.append((request.get_method(), request.full_url, request.data))
        if request.full_url.endswith("/run-now"):
            return FakeResponse(b'{"run_id": 7}')
        if "/jobs/list" in request.full_url:
            return FakeResponse(b'{"jobs": [{"job_id": 11}]}')
        return FakeResponse(b"")

    client = DatabricksClient("https://dbc.example", "secret", opener)
    client.upload("/Volumes/workspace/matinee/landing/shows/date=2026-12-18/shows.csv", b"x")
    assert client.run_job("matinee-daily", DAY) == 7
    assert calls[0][:2] == (
        "PUT",
        "https://dbc.example/api/2.0/fs/files/Volumes/workspace/matinee/landing/"
        "shows/date%3D2026-12-18/shows.csv?overwrite=true",
    )
    assert calls[1][1] == "https://dbc.example/api/2.2/jobs/list?name=matinee-daily"
    assert json.loads(calls[2][2]) == {"job_id": 11, "job_parameters": {"date": "2026-12-18"}}


def test_databricks_refuses_ambiguous_job():
    client = DatabricksClient("https://dbc.example", "t", lambda r, timeout: FakeResponse(b"{}"))
    with pytest.raises(RuntimeError, match="found 0"):
        client.run_job("matinee-daily", DAY)

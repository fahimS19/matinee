"""Configuration from environment variables only (ARCHITECTURE.md §2.2)."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

# Asia/Dhaka is UTC+06:00 all year (no daylight saving time), the same rule
# catalog-svc uses for ?date=. A fixed offset needs no tz database in the image.
DHAKA = timezone(timedelta(hours=6), "Asia/Dhaka")

RAW_TARGETS = ("s3", "local")


class ConfigError(ValueError):
    """A variable is missing or has a value the export cannot use."""


@dataclass(frozen=True)
class Config:
    export_date: date
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    catalog_url: str
    raw_target: str
    local_dir: str = "/tmp/export"
    s3_bucket: str = ""
    export_role_arn: str = ""
    aws_region: str = "us-east-1"
    databricks_enabled: bool = False
    databricks_host: str = ""
    databricks_token_parameter: str = ""
    databricks_volume: str = ""
    databricks_job_name: str = ""
    log_level: str = "info"


def today_in_dhaka(now: datetime) -> date:
    """The calendar day in Dhaka at the moment now (an aware datetime)."""
    return now.astimezone(DHAKA).date()


def _required(env: Mapping[str, str], name: str, example: str) -> str:
    value = env.get(name, "").strip()
    if value == "":
        raise ConfigError(f"{name} is required, e.g. {example}")
    return value


def _bool(env: Mapping[str, str], name: str) -> bool:
    raw = env.get(name, "false").strip().lower()
    if raw not in ("true", "false"):
        raise ConfigError(f"{name} must be true or false, got {raw!r}")
    return raw == "true"


def _date(env: Mapping[str, str], now: datetime) -> date:
    raw = env.get("EXPORT_DATE", "").strip()
    if raw == "":
        # The scheduled run exports the day it runs on.
        return today_in_dhaka(now)
    try:
        value = date.fromisoformat(raw)
    except ValueError:
        raise ConfigError(f"EXPORT_DATE must be YYYY-MM-DD, got {raw!r}") from None
    if value > today_in_dhaka(now):
        raise ConfigError(f"EXPORT_DATE {value} is in the future")
    return value


def from_env(env: Mapping[str, str], now: datetime) -> Config:
    raw_target = env.get("RAW_TARGET", "local").strip()
    if raw_target not in RAW_TARGETS:
        raise ConfigError(f"RAW_TARGET must be one of {RAW_TARGETS}, got {raw_target!r}")

    port_raw = env.get("DB_PORT", "5432").strip()
    if not port_raw.isdigit():
        raise ConfigError(f"DB_PORT must be a whole number, got {port_raw!r}")

    catalog_url = _required(env, "CATALOG_URL", "http://catalog-svc:8080").rstrip("/")
    if not catalog_url.startswith(("http://", "https://")):
        raise ConfigError("CATALOG_URL must start with http:// or https://")

    config = Config(
        export_date=_date(env, now),
        db_host=_required(env, "DB_HOST", "postgres.data.svc.cluster.local"),
        db_port=int(port_raw),
        db_name=env.get("DB_NAME", "bookings").strip(),
        db_user=env.get("DB_USER", "etl_reader").strip(),
        db_password=_required(env, "ETL_READER_DB_PASSWORD", "(from the Secret data-export-db)"),
        catalog_url=catalog_url,
        raw_target=raw_target,
        local_dir=env.get("LOCAL_DIR", "/tmp/export").strip(),
        s3_bucket=env.get("S3_BUCKET", "").strip(),
        export_role_arn=env.get("EXPORT_ROLE_ARN", "").strip(),
        aws_region=env.get("AWS_REGION", "us-east-1").strip(),
        databricks_enabled=_bool(env, "DATABRICKS_ENABLED"),
        databricks_host=env.get("DATABRICKS_HOST", "").strip().rstrip("/"),
        databricks_token_parameter=env.get("DATABRICKS_TOKEN_PARAMETER", "").strip(),
        databricks_volume=env.get("DATABRICKS_VOLUME", "").strip().rstrip("/"),
        databricks_job_name=env.get("DATABRICKS_JOB_NAME", "").strip(),
        log_level=env.get("LOG_LEVEL", "info"),
    )

    if config.raw_target == "s3" and not (config.s3_bucket and config.export_role_arn):
        raise ConfigError("RAW_TARGET=s3 needs S3_BUCKET and EXPORT_ROLE_ARN")
    if config.databricks_enabled:
        # The token is read from SSM with the export role, so S3 mode is needed too.
        if config.raw_target != "s3":
            raise ConfigError("DATABRICKS_ENABLED=true needs RAW_TARGET=s3")
        missing = [
            name
            for name, value in (
                ("DATABRICKS_HOST", config.databricks_host),
                ("DATABRICKS_TOKEN_PARAMETER", config.databricks_token_parameter),
                ("DATABRICKS_VOLUME", config.databricks_volume),
                ("DATABRICKS_JOB_NAME", config.databricks_job_name),
            )
            if not value
        ]
        if missing:
            raise ConfigError(f"DATABRICKS_ENABLED=true needs {', '.join(missing)}")
    return config

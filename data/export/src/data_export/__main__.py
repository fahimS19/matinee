"""Entry point: python -m data_export. Exports one day, prints a summary, exits."""

import logging
import os
import signal
import sys
from datetime import UTC, datetime
from functools import partial

from data_export import __version__
from data_export.config import ConfigError, from_env
from data_export.export import run
from data_export.logs import setup_logging
from data_export.sinks import (
    DatabricksClient,
    LocalStore,
    S3Store,
    export_session,
    read_token,
)
from data_export.sources import read_bookings, read_shows

logger = logging.getLogger("data_export")


def stop(signum: int, _frame: object) -> None:
    # Safe to stop anywhere: raw files are written only if new, and the
    # Databricks job starts only after every file is sent. A re-run finishes.
    logger.info("stop requested", extra={"fields": {"signal": signal.Signals(signum).name}})
    raise SystemExit(143)


def main() -> int:
    setup_logging(os.environ.get("LOG_LEVEL", "info"))
    signal.signal(signal.SIGTERM, stop)
    now = datetime.now(UTC)
    try:
        config = from_env(os.environ, now)
    except ConfigError as e:
        logger.error("invalid configuration", extra={"fields": {"reason": str(e)}})
        return 1

    logger.info(
        "run starting",
        extra={
            "fields": {
                "version": __version__,
                "date": config.export_date.isoformat(),
                "raw_target": config.raw_target,
                "databricks": config.databricks_enabled,
            }
        },
    )
    try:
        databricks = None
        if config.raw_target == "s3":
            session = export_session(config.export_role_arn, config.aws_region)
            raw = S3Store(session.client("s3"), config.s3_bucket)
            if config.databricks_enabled:
                token = read_token(session, config.databricks_token_parameter)
                databricks = DatabricksClient(config.databricks_host, token)
        else:
            raw = LocalStore(config.local_dir)

        summary = run(
            config.export_date,
            partial(read_bookings, config),
            partial(read_shows, config),
            raw,
            databricks,
            config.databricks_volume,
            config.databricks_job_name,
            now,
        )
    except Exception:
        logger.exception(
            "export failed", extra={"fields": {"date": config.export_date.isoformat()}}
        )
        return 1
    logger.info("summary", extra={"fields": summary.as_fields()})
    return 0


if __name__ == "__main__":
    sys.exit(main())

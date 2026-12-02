"""Entry point: python -m payment_svc

Wires configuration, logging, the database pool and schema, and uvicorn.
Routes and middleware live in app.py.
"""

import logging
import os
import sys
import time

import uvicorn
from psycopg_pool import ConnectionPool

from payment_svc.app import create_app
from payment_svc.logs import setup_logging
from payment_svc.repository import PostgresRepository

SHUTDOWN_TIMEOUT_SECONDS = 20
POOL_MAX_SIZE = 5  # matches uvicorn's single process; enough for this mock's load

# The schema step is retried so a pod that starts before PostgreSQL waits a
# little instead of crash-looping straight away (ADR-035).
SCHEMA_RETRY_EVERY_SECONDS = 2
SCHEMA_RETRY_FOR_SECONDS = 30

logger = logging.getLogger("payment_svc")


def ensure_schema(repo: PostgresRepository) -> None:
    """Run the embedded schema, retrying while the database is not reachable yet."""
    deadline = time.monotonic() + SCHEMA_RETRY_FOR_SECONDS
    while True:
        try:
            repo.ensure_schema(timeout=SCHEMA_RETRY_EVERY_SECONDS)
            logger.info("database schema ready")
            return
        except Exception as err:
            if time.monotonic() >= deadline:
                raise
            logger.warning(
                "database not ready, retrying",
                extra={"fields": {"error": str(err), "retry_in": f"{SCHEMA_RETRY_EVERY_SECONDS}s"}},
            )
            time.sleep(SCHEMA_RETRY_EVERY_SECONDS)


def main() -> None:
    setup_logging(os.environ.get("LOG_LEVEL", "info"))
    port = int(os.environ.get("PORT", "8080"))

    # Fail fast on missing configuration. The URL holds a password, so it is never logged.
    database_url = os.environ.get("DATABASE_URL", "")
    if not database_url:
        logger.error("DATABASE_URL is not set")
        sys.exit(1)

    # open(wait=False): the pool connects in the background; ensure_schema waits for it.
    # check: test each connection before handing it out, so connections broken by a
    # database restart are replaced instead of failing the next request.
    pool = ConnectionPool(
        database_url,
        min_size=1,
        max_size=POOL_MAX_SIZE,
        open=False,
        check=ConnectionPool.check_connection,
    )
    pool.open(wait=False)
    try:
        repo = PostgresRepository(pool)
        try:
            ensure_schema(repo)
        except Exception as err:
            logger.error("cannot create database schema", extra={"fields": {"error": str(err)}})
            sys.exit(1)

        # uvicorn handles SIGTERM and SIGINT: it stops accepting connections and waits
        # for in-flight requests, at most timeout_graceful_shutdown seconds.
        logger.info("server starting", extra={"fields": {"port": port}})
        uvicorn.run(
            create_app(repo),
            host="0.0.0.0",
            port=port,
            log_config=None,  # keep our JSON logging instead of uvicorn's own format
            access_log=False,  # our middleware already writes one line per request
            timeout_graceful_shutdown=SHUTDOWN_TIMEOUT_SECONDS,
        )
    finally:
        pool.close()  # after shutdown: in-flight requests have finished
        logger.info("stopped")


if __name__ == "__main__":
    main()

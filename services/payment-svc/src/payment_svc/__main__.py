"""Entry point: python -m payment_svc"""

import os

import uvicorn

from payment_svc.app import create_app
from payment_svc.logs import setup_logging

SHUTDOWN_TIMEOUT_SECONDS = 20


def main() -> None:
    setup_logging(os.environ.get("LOG_LEVEL", "info"))
    port = int(os.environ.get("PORT", "8080"))

    # uvicorn handles SIGTERM and SIGINT: it stops accepting connections and waits
    # for in-flight requests, at most timeout_graceful_shutdown seconds.
    uvicorn.run(
        create_app(),
        host="0.0.0.0",
        port=port,
        log_config=None,  # keep our JSON logging instead of uvicorn's own format
        access_log=False,  # our middleware already writes one line per request
        timeout_graceful_shutdown=SHUTDOWN_TIMEOUT_SECONDS,
    )


if __name__ == "__main__":
    main()

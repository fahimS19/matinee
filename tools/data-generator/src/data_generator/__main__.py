"""Entry point: python -m data_generator. Runs once, prints a summary, exits."""

import logging
import os
import signal
import sys
import threading

from data_generator import __version__
from data_generator.api import HttpApi
from data_generator.config import ConfigError, from_env
from data_generator.generator import Generator, exit_code
from data_generator.logs import setup_logging

logger = logging.getLogger("data_generator")


def main() -> int:
    setup_logging(os.environ.get("LOG_LEVEL", "info"))
    try:
        config = from_env(os.environ)
    except ConfigError as e:
        logger.error("invalid configuration", extra={"fields": {"reason": str(e)}})
        return 1

    stop = threading.Event()

    def request_stop(signum: int, _frame: object) -> None:
        logger.info("stop requested", extra={"fields": {"signal": signal.Signals(signum).name}})
        stop.set()

    # SIGTERM is sent by Kubernetes, SIGINT by Ctrl+C. Both: finish the current
    # action, release a hold still owned, print the summary, exit.
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    fields = {
        "version": __version__,
        "base_url": config.base_url,
        "bookings": config.bookings,
        "new_users": config.new_users,
        "seed": config.seed,
    }
    logger.info("run starting", extra={"fields": fields})

    summary = Generator(HttpApi(config.base_url), config, stop).run()
    logger.info("summary", extra={"fields": summary.as_fields()})
    return exit_code(summary)


if __name__ == "__main__":
    sys.exit(main())

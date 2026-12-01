"""Entry point: python -m notification_svc"""

import logging
import os
import signal
import threading

from notification_svc.health import HealthServer
from notification_svc.logs import setup_logging
from notification_svc.metrics import Metrics

SHUTDOWN_TIMEOUT_SECONDS = 20

logger = logging.getLogger("notification_svc")


def main() -> None:
    setup_logging(os.environ.get("LOG_LEVEL", "info"))
    port = int(os.environ.get("PORT", "8080"))

    stop = threading.Event()

    def request_stop(signum: int, _frame: object) -> None:
        logger.info("shutting down", extra={"fields": {"signal": signal.Signals(signum).name}})
        stop.set()

    # SIGTERM is sent by Kubernetes, SIGINT by Ctrl+C.
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    server = HealthServer("0.0.0.0", port, Metrics())
    http_thread = threading.Thread(target=server.serve_forever, name="health-http", daemon=True)
    http_thread.start()
    logger.info("server starting", extra={"fields": {"port": port}})

    # The RabbitMQ consumer will run here later. For now the main thread just waits.
    # Waiting in 1-second steps keeps Ctrl+C working on Windows, where a wait
    # without a timeout can't be interrupted.
    while not stop.wait(timeout=1):
        pass

    server.shutdown()  # ends serve_forever()
    server.server_close()  # closes the listening socket
    http_thread.join(timeout=SHUTDOWN_TIMEOUT_SECONDS)
    logger.info("stopped")


if __name__ == "__main__":
    main()

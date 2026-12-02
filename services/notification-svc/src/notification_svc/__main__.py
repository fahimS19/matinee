"""Entry point: python -m notification_svc"""

import logging
import os
import signal
import sys
import threading

from notification_svc.consumer import Consumer
from notification_svc.handler import Handler, SeenEvents
from notification_svc.health import HealthServer
from notification_svc.logs import setup_logging
from notification_svc.metrics import Metrics
from notification_svc.sender import LogSender, build_sender

SHUTDOWN_TIMEOUT_SECONDS = 20

logger = logging.getLogger("notification_svc")


def main() -> None:
    setup_logging(os.environ.get("LOG_LEVEL", "info"))
    port = int(os.environ.get("PORT", "8080"))
    rabbitmq_url = os.environ.get("RABBITMQ_URL", "")
    if not rabbitmq_url:
        logger.error("RABBITMQ_URL is required")
        sys.exit(1)

    stop = threading.Event()

    def request_stop(signum: int, _frame: object) -> None:
        logger.info("shutting down", extra={"fields": {"signal": signal.Signals(signum).name}})
        stop.set()

    # SIGTERM is sent by Kubernetes, SIGINT by Ctrl+C.
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    metrics = Metrics()
    sender = build_sender(os.environ)
    delivery = "log" if isinstance(sender, LogSender) else "smtp"
    consumer = Consumer(rabbitmq_url, Handler(sender, metrics, SeenEvents()), stop)

    server = HealthServer("0.0.0.0", port, metrics, consumer.is_ready)
    http_thread = threading.Thread(target=server.serve_forever, name="health-http", daemon=True)
    http_thread.start()
    logger.info("server starting", extra={"fields": {"port": port, "delivery": delivery}})

    # Blocks until SIGTERM/SIGINT: then it stops consuming, finishes the
    # current message and closes the connection.
    consumer.run()

    server.shutdown()  # ends serve_forever()
    server.server_close()  # closes the listening socket
    http_thread.join(timeout=SHUTDOWN_TIMEOUT_SECONDS)
    logger.info("stopped")


if __name__ == "__main__":
    main()

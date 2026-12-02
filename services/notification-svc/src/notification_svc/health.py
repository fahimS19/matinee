"""Small HTTP server for /healthz, /readyz and /metrics.

notification-svc is a worker: its real job (consuming RabbitMQ messages) blocks
the main thread. Kubernetes probes and Prometheus still need these three paths,
so Python's built-in HTTP server answers them from a background thread. No web
framework is needed for three fixed paths.
"""

import json
import logging
import time
import uuid
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from notification_svc.metrics import Metrics

REQUEST_ID_HEADER = "X-Request-ID"
MAX_REQUEST_ID_LENGTH = 128  # stops a client from filling our logs with a huge header

logger = logging.getLogger("notification_svc")


class HealthServer(ThreadingHTTPServer):
    """ThreadingHTTPServer that also carries the metrics and the readiness check,
    so the handler can reach them."""

    def __init__(
        self,
        host: str,
        port: int,
        metrics: Metrics,
        is_ready: Callable[[], bool] = lambda: True,
    ) -> None:
        super().__init__((host, port), HealthHandler)
        self.metrics = metrics
        self.is_ready = is_ready  # the consumer's "connected and consuming" flag


class HealthHandler(BaseHTTPRequestHandler):
    server: HealthServer  # tells readers (and editors) which server type we get

    def do_GET(self) -> None:  # http.server calls do_<METHOD>; the name is fixed
        start = time.perf_counter()
        request_id = self.headers.get(REQUEST_ID_HEADER, "")
        if not request_id or len(request_id) > MAX_REQUEST_ID_LENGTH:
            request_id = str(uuid.uuid4())
        path = self.path.split("?", 1)[0]

        if path == "/healthz" or (path == "/readyz" and self.server.is_ready()):
            route, status = path, 200
            content_type, body = "application/json", json.dumps({"status": "ok"}).encode()
        elif path == "/readyz":
            route, status = path, 503
            error = {"error": {"code": "NOT_READY", "message": "not consuming from RabbitMQ"}}
            content_type, body = "application/json", json.dumps(error).encode()
        elif path == "/metrics":
            route, status = path, 200
            content_type, body = CONTENT_TYPE_LATEST, generate_latest(self.server.metrics.registry)
        else:
            # Any other path shares the label "unmatched" so random URLs can't
            # create an unlimited number of metric series.
            route, status = "unmatched", 404
            error = {"error": {"code": "NOT_FOUND", "message": "not found"}}
            content_type, body = "application/json", json.dumps(error).encode()

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header(REQUEST_ID_HEADER, request_id)
        self.end_headers()
        self.wfile.write(body)

        seconds = time.perf_counter() - start
        self.server.metrics.observe("GET", route, status, seconds)
        logger.info(
            "request",
            extra={
                "fields": {
                    "request_id": request_id,
                    "method": "GET",
                    "route": route,
                    "path": path,
                    "status": status,
                    "duration_ms": round(seconds * 1000),
                }
            },
        )

    def log_message(self, format: str, *args: object) -> None:
        """Silence http.server's own stderr access log; we write a JSON line instead."""

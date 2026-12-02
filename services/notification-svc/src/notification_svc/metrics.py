"""Prometheus metrics: HTTP requests and notifications."""

from prometheus_client import CollectorRegistry, Counter, Histogram, ProcessCollector

LABELS = ["method", "route", "status"]
NOTIFICATION_RESULTS = ("sent", "duplicate", "rejected", "failed")


class Metrics:
    """Own registry per server, so tests can create several servers without
    "duplicated timeseries" errors."""

    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        ProcessCollector(registry=self.registry)  # process_* (CPU, memory); Linux only
        self.requests = Counter(
            "http_requests_total",
            "HTTP requests handled, by method, route and status.",
            LABELS,
            registry=self.registry,
        )
        self.duration = Histogram(
            "http_request_duration_seconds",
            "HTTP request duration in seconds, by method, route and status.",
            LABELS,
            registry=self.registry,
        )
        self.notifications = Counter(
            "notifications_total",
            "booking.confirmed messages handled, by result (sent, duplicate, rejected, failed).",
            ["result"],
            registry=self.registry,
        )
        # Create every series at 0, so a dashboard shows 0 instead of "no data".
        for result in NOTIFICATION_RESULTS:
            self.notifications.labels(result)

    def count_notification(self, result: str) -> None:
        self.notifications.labels(result).inc()

    def observe(self, method: str, route: str, status: int, seconds: float) -> None:
        self.requests.labels(method, route, str(status)).inc()
        self.duration.labels(method, route, str(status)).observe(seconds)

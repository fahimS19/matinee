"""Prometheus metrics for HTTP requests."""

from prometheus_client import CollectorRegistry, Counter, Histogram, ProcessCollector

LABELS = ["method", "route", "status"]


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

    def observe(self, method: str, route: str, status: int, seconds: float) -> None:
        self.requests.labels(method, route, str(status)).inc()
        self.duration.labels(method, route, str(status)).observe(seconds)

"""FastAPI app: routes plus the middleware every request passes through."""

import logging
import time
import uuid

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.routing import Match

from payment_svc.metrics import Metrics

REQUEST_ID_HEADER = "X-Request-ID"
MAX_REQUEST_ID_LENGTH = 128  # stops a client from filling our logs with a huge header

logger = logging.getLogger("payment_svc")


def create_app() -> FastAPI:
    # No /docs or /openapi.json: this is an internal service with a documented contract.
    app = FastAPI(title="payment-svc", docs_url=None, redoc_url=None, openapi_url=None)
    metrics = Metrics()

    def route_of(request: Request) -> str:
        """Route pattern (e.g. "/payments/{payment_id}"), or "unmatched" so
        random URLs can't create an unlimited number of metric series."""
        for route in app.router.routes:
            match, _ = route.matches(request.scope)
            if match == Match.FULL:
                return route.path
        return "unmatched"

    @app.middleware("http")
    async def observe(request: Request, call_next):
        start = time.perf_counter()
        request_id = request.headers.get(REQUEST_ID_HEADER, "")
        if not request_id or len(request_id) > MAX_REQUEST_ID_LENGTH:
            request_id = str(uuid.uuid4())
        request.state.request_id = request_id  # handlers will pass it on to other services

        status = 500  # used if the handler raises
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            seconds = time.perf_counter() - start
            route = route_of(request)
            metrics.observe(request.method, route, status, seconds)
            logger.info(
                "request",
                extra={
                    "fields": {
                        "request_id": request_id,
                        "method": request.method,
                        "route": route,
                        "path": request.url.path,
                        "status": status,
                        "duration_ms": round(seconds * 1000),
                    }
                },
            )

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        """Liveness: the process is alive."""
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz() -> dict[str, str]:
        """Readiness: will check PostgreSQL once the service has a database."""
        return {"status": "ok"}

    @app.get("/metrics")
    def metrics_endpoint() -> Response:
        return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    return app

"""FastAPI app: routes plus the middleware every request passes through."""

import logging
import time
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from payment_svc.metrics import Metrics
from payment_svc.payments import (
    CreatePaymentRequest,
    CreatePaymentResponse,
    PaymentResponse,
    same_request,
    to_new_payment,
)
from payment_svc.repository import PaymentRepository

REQUEST_ID_HEADER = "X-Request-ID"
MAX_REQUEST_ID_LENGTH = 128  # stops a client from filling our logs with a huge header

# Validation messages per field. Built from field names only: Pydantic's own error
# details contain the rejected input, which could be a card number.
FIELD_MESSAGES = {
    "idempotencyKey": "idempotencyKey is required (1-100 characters)",
    "bookingId": "bookingId is required (1-100 characters)",
    "userId": "userId is required (1-100 characters)",
    "amountCents": "amountCents must be a positive integer",
    "currency": "currency must be BDT",
    "cardNumber": "cardNumber must be 13-19 digits",
}
HTTP_ERROR_CODES = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}

logger = logging.getLogger("payment_svc")


class ApiError(Exception):
    """An expected error answered in the ARCHITECTURE.md §2.2 format."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def validation_message(errors: list[dict]) -> str:
    """Message for the first invalid field; never includes the rejected value."""
    loc = errors[0]["loc"] if errors else ()
    field = loc[1] if len(loc) > 1 and loc[0] == "body" else None
    return FIELD_MESSAGES.get(field, "body must be a JSON object")


def create_app(repo: PaymentRepository) -> FastAPI:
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

        try:
            response = await call_next(request)
        except Exception:
            # Unexpected failure (e.g. database down): log the cause, answer a generic 500.
            # Request bodies are never logged.
            logger.exception("request failed", extra={"fields": {"request_id": request_id}})
            response = error_response(500, "INTERNAL", "something went wrong")

        response.headers[REQUEST_ID_HEADER] = request_id
        seconds = time.perf_counter() - start
        route = route_of(request)
        metrics.observe(request.method, route, response.status_code, seconds)
        logger.info(
            "request",
            extra={
                "fields": {
                    "request_id": request_id,
                    "method": request.method,
                    "route": route,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round(seconds * 1000),
                }
            },
        )
        return response

    @app.exception_handler(ApiError)
    async def api_error(_: Request, exc: ApiError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(400, "VALIDATION_ERROR", validation_message(list(exc.errors())))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = HTTP_ERROR_CODES.get(exc.status_code, "HTTP_ERROR")
        return error_response(exc.status_code, code, str(exc.detail))

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        """Liveness: the process is alive."""
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz(request: Request) -> JSONResponse:
        """Readiness: only when PostgreSQL answers."""
        try:
            repo.ping()
        except Exception as err:
            logger.warning(
                "not ready: database unreachable",
                extra={"fields": {"request_id": request.state.request_id, "error": str(err)}},
            )
            return JSONResponse({"status": "unavailable"}, status_code=503)
        return JSONResponse({"status": "ok"})

    @app.get("/metrics")
    def metrics_endpoint() -> Response:
        return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    @app.post("/payments", status_code=201)
    def create_payment(
        body: CreatePaymentRequest, request: Request, response: Response
    ) -> CreatePaymentResponse:
        """201 for a new key; 200 with the stored result for a repeat; 409 if the
        repeat has a different body. A decline is a normal result, not an error."""
        new = to_new_payment(body)  # from here on only the last 4 digits exist
        log_fields = {"request_id": request.state.request_id, "card_last4": new.card_last4}

        created = repo.insert_if_absent(new)
        if created is not None:
            logger.info(
                "payment created",
                extra={
                    "fields": {**log_fields, "payment_id": created.id, "status": created.status}
                },
            )
            return CreatePaymentResponse(paymentId=created.id, status=created.status)

        # The key exists already (an earlier or a simultaneous request inserted it).
        stored = repo.get_by_key(new.idempotency_key)
        if stored is None:
            raise RuntimeError("idempotency key conflicted but no row was found")
        if not same_request(stored, new):
            logger.info(
                "idempotency conflict", extra={"fields": {**log_fields, "payment_id": stored.id}}
            )
            raise ApiError(
                409, "IDEMPOTENCY_CONFLICT", "idempotencyKey was already used with another body"
            )

        logger.info(
            "payment replayed",
            extra={"fields": {**log_fields, "payment_id": stored.id, "status": stored.status}},
        )
        response.status_code = 200
        return CreatePaymentResponse(paymentId=stored.id, status=stored.status)

    @app.get("/payments/{payment_id}")
    def get_payment(payment_id: str) -> PaymentResponse:
        try:
            uuid.UUID(payment_id)  # not a UUID: cannot exist, and Postgres would reject it
        except ValueError:
            raise ApiError(404, "NOT_FOUND", "payment not found") from None
        payment = repo.get_by_id(payment_id)
        if payment is None:
            raise ApiError(404, "NOT_FOUND", "payment not found")
        return PaymentResponse.from_payment(payment)

    return app

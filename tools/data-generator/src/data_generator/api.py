"""The public API, behind a small interface so the flow can be tested with a fake.

HttpApi talks to the gateway (or the Vite dev proxy locally) with urllib.request.
Every request carries the generator's User-Agent (ADR-026) and a fresh X-Request-ID.
"""

import http.client
import json
import logging
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Protocol
from urllib.parse import quote

from data_generator import __version__

USER_AGENT = f"matinee-data-generator/{__version__}"
# A booking can take a few seconds inside booking-svc (catalog call, payment call with
# a 2 s timeout and one retry), so the client waits longer than the services do.
TIMEOUT_SECONDS = 10
GET_RETRY_WAIT_SECONDS = 0.5

logger = logging.getLogger("data_generator.api")


class ApiError(Exception):
    """A failed call. status 0 means no HTTP answer at all (refused, timeout)."""

    def __init__(self, status: int, code: str, message: str, request_id: str) -> None:
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.request_id = request_id

    @property
    def is_failure(self) -> bool:
        """5xx or no answer: the platform failed, not the customer's request."""
        return self.status == 0 or self.status >= 500


class Api(Protocol):
    """The routes the generator uses (ARCHITECTURE.md §2.4)."""

    def register(self, email: str, password: str, name: str) -> dict[str, Any]: ...
    def login(self, email: str, password: str) -> dict[str, Any]: ...
    def list_movies(self) -> list[dict[str, Any]]: ...
    def list_movie_shows(self, movie_id: str, date: str) -> list[dict[str, Any]]: ...
    def seat_map(self, show_id: str) -> dict[str, Any]: ...
    def create_hold(self, token: str, show_id: str, seats: list[str]) -> dict[str, Any]: ...
    def release_hold(self, token: str, hold_id: str) -> None: ...
    def create_booking(self, token: str, hold_id: str, card_number: str) -> dict[str, Any]: ...


def _error_from_body(status: int, raw: bytes, request_id: str) -> ApiError:
    """Reads the {"error":{"code","message"}} body every service returns (§2.2)."""
    try:
        error = json.loads(raw)["error"]
        return ApiError(status, str(error["code"]), str(error.get("message", "")), request_id)
    except ValueError, KeyError, TypeError:
        # A proxy or gateway error page is not JSON.
        return ApiError(
            status, f"HTTP_{status}", f"request failed with status {status}", request_id
        )


class HttpApi:
    def __init__(self, base_url: str, timeout: float = TIMEOUT_SECONDS) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _send(self, method: str, path: str, body: Any, token: str | None) -> Any:
        """One HTTP request, one log line. Bodies are never logged (passwords, cards)."""
        request_id = str(uuid.uuid4())
        headers = {
            "User-Agent": USER_AGENT,
            "X-Request-ID": request_id,
            "Accept": "application/json",
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"

        req = urllib.request.Request(
            self.base_url + path, data=data, headers=headers, method=method
        )
        started = time.monotonic()
        status = 0
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                status = resp.status
                raw = resp.read()
        except urllib.error.HTTPError as e:  # 4xx / 5xx: the server answered
            status = e.code
            error = _error_from_body(status, e.read(), request_id)
        except (OSError, http.client.HTTPException) as e:
            # No usable answer: refused, timed out, connection dropped mid-response.
            # (URLError, TimeoutError and ConnectionError are all OSError.)
            error = ApiError(0, "NETWORK_ERROR", str(getattr(e, "reason", e)), request_id)
        else:
            error = None
        finally:
            fields = {
                "request_id": request_id,
                "method": method,
                "path": path,
                "status": status,
                "duration_ms": round((time.monotonic() - started) * 1000),
            }
            logger.info("api call", extra={"fields": fields})

        if error is not None:
            raise error
        return json.loads(raw) if raw else None

    def _request(self, method: str, path: str, body: Any = None, token: str | None = None) -> Any:
        try:
            return self._send(method, path, body, token)
        except ApiError as e:
            # Only GETs are retried (§2.2: retry only idempotent calls), once.
            if method != "GET" or not e.is_failure:
                raise
        time.sleep(GET_RETRY_WAIT_SECONDS)
        return self._send(method, path, body, token)

    # user-svc
    def register(self, email: str, password: str, name: str) -> dict[str, Any]:
        body = {"email": email, "password": password, "name": name}
        return self._request("POST", "/api/users/register", body)

    def login(self, email: str, password: str) -> dict[str, Any]:
        return self._request("POST", "/api/users/login", {"email": email, "password": password})

    # catalog-svc
    def list_movies(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/catalog/movies")

    def list_movie_shows(self, movie_id: str, date: str) -> list[dict[str, Any]]:
        return self._request("GET", f"/api/catalog/movies/{quote(movie_id)}/shows?date={date}")

    # booking-svc
    def seat_map(self, show_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/booking/shows/{quote(show_id)}/seats")

    def create_hold(self, token: str, show_id: str, seats: list[str]) -> dict[str, Any]:
        body = {"showId": show_id, "seats": seats}
        return self._request("POST", "/api/booking/holds", body, token)

    def release_hold(self, token: str, hold_id: str) -> None:
        self._request("DELETE", f"/api/booking/holds/{quote(hold_id)}", token=token)

    def create_booking(self, token: str, hold_id: str, card_number: str) -> dict[str, Any]:
        body = {"holdId": hold_id, "cardNumber": card_number}
        return self._request("POST", "/api/booking/bookings", body, token)

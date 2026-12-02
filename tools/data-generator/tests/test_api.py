"""HttpApi against a small local HTTP server (standard library), no Matinee services."""

import json
import logging
import socket
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from data_generator import __version__, api
from data_generator.api import ApiError, HttpApi
from data_generator.logs import JsonFormatter


class Recorder(BaseHTTPRequestHandler):
    seen: list[tuple[str, str, dict[str, str]]] = []

    def _answer(self, status: int, body: bytes, content_type: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        if length:
            self.rfile.read(length)
        # Header names compared in lower case (HTTP names are case-insensitive).
        headers = {k.lower(): v for k, v in self.headers.items()}
        Recorder.seen.append((self.command, self.path, headers))
        if self.path == "/api/catalog/movies":
            self._answer(200, b'[{"id":"mv-001"}]')
        elif self.path == "/api/booking/holds":
            self._answer(409, b'{"error":{"code":"SEAT_TAKEN","message":"seats taken"}}')
        elif self.path == "/api/users/login":
            self._answer(502, b"<html>Bad Gateway</html>", "text/html")
        elif self.path.startswith("/api/booking/holds/"):
            self.send_response(204)
            self.end_headers()
        else:  # seat map, bookings: the service is broken
            self._answer(503, b'{"error":{"code":"DEPENDENCY_UNAVAILABLE","message":"down"}}')

    do_GET = do_POST = do_DELETE = _handle

    def log_message(self, *args) -> None:  # keep test output quiet
        pass


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr(api, "GET_RETRY_WAIT_SECONDS", 0)
    Recorder.seen = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield HttpApi(f"http://127.0.0.1:{srv.server_address[1]}")
    srv.shutdown()
    srv.server_close()


def test_every_request_has_user_agent_and_a_fresh_request_id(server):
    assert server.list_movies() == [{"id": "mv-001"}]
    server.list_movies()
    server.release_hold("tok", "h-1")

    ids = [headers["x-request-id"] for _, _, headers in Recorder.seen]
    assert len(set(ids)) == 3
    assert all(uuid.UUID(i).version == 4 for i in ids)
    for _, _, headers in Recorder.seen:
        assert headers["user-agent"] == f"matinee-data-generator/{__version__}"
    assert Recorder.seen[-1][2]["authorization"] == "Bearer tok"
    assert "authorization" not in Recorder.seen[0][2]


def test_error_body_becomes_api_error(server):
    with pytest.raises(ApiError) as e:
        server.create_hold("tok", "sh-1", ["A1"])
    assert (e.value.status, e.value.code) == (409, "SEAT_TAKEN")
    assert not e.value.is_failure
    assert e.value.request_id == Recorder.seen[-1][2]["x-request-id"]


def test_non_json_error_page(server):
    with pytest.raises(ApiError) as e:
        server.login("a@example.com", "pw-12345678")
    assert (e.value.status, e.value.code) == (502, "HTTP_502")
    assert e.value.is_failure


def test_get_is_retried_once_post_is_not(server):
    with pytest.raises(ApiError) as e:
        server.seat_map("sh-1")
    assert e.value.code == "DEPENDENCY_UNAVAILABLE"
    assert [m for m, _, _ in Recorder.seen] == ["GET", "GET"]

    Recorder.seen = []
    with pytest.raises(ApiError):
        server.create_booking("tok", "h-1", "4111111111111111")
    assert [m for m, _, _ in Recorder.seen] == ["POST"]


def test_no_answer_is_status_zero():
    # A port nobody listens on: the connection is refused.
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with pytest.raises(ApiError) as e:
        HttpApi(f"http://127.0.0.1:{port}", timeout=5).login("a@example.com", "pw-12345678")
    assert (e.value.status, e.value.code) == (0, "NETWORK_ERROR")
    assert e.value.is_failure


def test_call_log_has_no_bodies(server, caplog):
    caplog.set_level(logging.INFO)
    with pytest.raises(ApiError):
        server.login("ana@example.com", "very-secret-password")
    with pytest.raises(ApiError):
        server.create_booking("tok", "h-1", "4111111111111111")
    text = "\n".join(JsonFormatter().format(r) for r in caplog.records)

    assert "very-secret-password" not in text
    assert "4111111111111111" not in text
    assert "ana@example.com" not in text
    line = json.loads(JsonFormatter().format(caplog.records[0]))
    assert line["msg"] == "api call"
    assert line["path"] == "/api/users/login"
    assert line["status"] == 502
    assert line["request_id"]

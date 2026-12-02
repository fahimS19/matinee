import json
import threading
import urllib.error
import urllib.request

from notification_svc.health import HealthServer
from notification_svc.metrics import Metrics


def test_healthz_returns_ok_and_echoes_request_id() -> None:
    # Port 0 = let the OS pick a free port; 127.0.0.1 = not reachable from outside.
    server = HealthServer("127.0.0.1", 0, Metrics())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        port = server.server_address[1]
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/healthz", headers={"X-Request-ID": "test-123"}
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.status == 200
            assert json.loads(response.read()) == {"status": "ok"}
            assert response.headers["X-Request-ID"] == "test-123"
    finally:
        server.shutdown()
        server.server_close()


def test_readyz_follows_the_consumer() -> None:
    ready = False
    server = HealthServer("127.0.0.1", 0, Metrics(), lambda: ready)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/readyz"
        try:
            urllib.request.urlopen(url, timeout=5)
            raise AssertionError("expected 503")
        except urllib.error.HTTPError as err:
            assert err.code == 503
            assert json.loads(err.read())["error"]["code"] == "NOT_READY"

        ready = True
        with urllib.request.urlopen(url, timeout=5) as response:
            assert response.status == 200
    finally:
        server.shutdown()
        server.server_close()

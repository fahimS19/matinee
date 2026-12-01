import json
import threading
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

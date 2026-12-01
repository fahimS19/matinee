from fastapi.testclient import TestClient

from payment_svc.app import create_app


def test_healthz_returns_ok_and_echoes_request_id() -> None:
    client = TestClient(create_app())

    response = client.get("/healthz", headers={"X-Request-ID": "test-123"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"] == "test-123"

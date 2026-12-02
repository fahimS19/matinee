from fastapi.testclient import TestClient


def test_healthz_returns_ok_and_echoes_request_id(client: TestClient) -> None:
    response = client.get("/healthz", headers={"X-Request-ID": "test-123"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"] == "test-123"


def test_readyz_ok_when_database_answers(client: TestClient) -> None:
    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_503_when_database_unreachable(client: TestClient, repo) -> None:
    repo.ping_error = ConnectionError("connection refused")

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_unknown_route_uses_error_format(client: TestClient) -> None:
    response = client.get("/nope")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"

import logging

import pytest
from fastapi.testclient import TestClient

from payment_svc.logs import JsonFormatter

APPROVED_CARD = "4111111111111111"
DECLINED_CARD = "4000000000000002"


def body(**overrides) -> dict:
    """A valid POST /payments body; keyword arguments replace fields."""
    valid = {
        "idempotencyKey": "booking-1",
        "bookingId": "booking-1",
        "userId": "user-1",
        "amountCents": 80000,
        "currency": "BDT",
        "cardNumber": APPROVED_CARD,
    }
    return valid | overrides


def error_code(response) -> str:
    return response.json()["error"]["code"]


def test_approves_normal_card(client: TestClient, repo) -> None:
    response = client.post("/payments", json=body())

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "APPROVED"
    assert set(data) == {"paymentId", "status"}
    assert repo.by_key["booking-1"].card_last4 == "1111"


def test_declines_test_card_as_normal_result(client: TestClient) -> None:
    response = client.post("/payments", json=body(cardNumber=DECLINED_CARD))

    assert response.status_code == 201
    assert response.json()["status"] == "DECLINED"


def test_replay_returns_stored_result_without_new_row(client: TestClient, repo) -> None:
    first = client.post("/payments", json=body(cardNumber=DECLINED_CARD))
    second = client.post("/payments", json=body(cardNumber=DECLINED_CARD))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json() == first.json()
    assert len(repo.by_key) == 1


def test_same_key_different_body_is_conflict(client: TestClient, repo) -> None:
    client.post("/payments", json=body())

    response = client.post("/payments", json=body(amountCents=1))

    assert response.status_code == 409
    assert error_code(response) == "IDEMPOTENCY_CONFLICT"
    assert repo.by_key["booking-1"].amount_cents == 80000
    assert len(repo.by_key) == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"cardNumber": "411111111111"},  # 12 digits
        {"cardNumber": "41111111111111111111"},  # 20 digits
        {"cardNumber": "4111-1111-1111-1111"},
        {"cardNumber": "4111 1111 1111 1111"},
        {"cardNumber": 4111111111111111},  # number, not string
        {"amountCents": 0},
        {"amountCents": -100},
        {"amountCents": "100"},
        {"amountCents": 10.5},
        {"currency": "USD"},
        {"currency": "bdt"},
        {"idempotencyKey": ""},
        {"bookingId": "   "},
        {"userId": ""},
        {"userId": None},
    ],
)
def test_validation_errors(client: TestClient, repo, overrides: dict) -> None:
    response = client.post("/payments", json=body(**overrides))

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert repo.by_key == {}


def test_missing_field_is_validation_error(client: TestClient) -> None:
    data = body()
    del data["cardNumber"]

    response = client.post("/payments", json=data)

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "cardNumber must be 13-19 digits"


def test_body_that_is_not_json_is_validation_error(client: TestClient) -> None:
    response = client.post(
        "/payments", content="not json", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"


def test_get_payment_returns_only_last4(client: TestClient) -> None:
    payment_id = client.post("/payments", json=body()).json()["paymentId"]

    response = client.get(f"/payments/{payment_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["paymentId"] == payment_id
    assert data["cardLast4"] == "1111"
    assert data["amountCents"] == 80000
    assert data["status"] == "APPROVED"
    assert APPROVED_CARD not in response.text


@pytest.mark.parametrize("payment_id", ["9b1f4c2e-0d1a-4d8e-9a65-3c1f0b7e2a11", "not-a-uuid"])
def test_get_unknown_payment_is_404(client: TestClient, payment_id: str) -> None:
    response = client.get(f"/payments/{payment_id}")

    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


def test_responses_never_contain_full_card_number(client: TestClient) -> None:
    responses = [
        client.post("/payments", json=body()),
        client.post("/payments", json=body()),  # replay
        client.post("/payments", json=body(amountCents=5)),  # conflict
        client.post("/payments", json=body(idempotencyKey="k2", cardNumber=DECLINED_CARD)),
        client.post("/payments", json=body(idempotencyKey="k3", cardNumber=APPROVED_CARD + "x")),
    ]
    for response in responses:
        assert APPROVED_CARD not in response.text
        assert DECLINED_CARD not in response.text


def test_database_failure_is_generic_500(client: TestClient, repo) -> None:
    def broken(_):
        raise ConnectionError("database down")

    repo.insert_if_absent = broken

    response = client.post("/payments", json=body(), headers={"X-Request-ID": "req-500"})

    assert response.status_code == 500
    assert error_code(response) == "INTERNAL"
    assert response.headers["X-Request-ID"] == "req-500"


def test_card_number_never_logged(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)

    client.post("/payments", json=body())
    client.post("/payments", json=body())  # replay
    client.post("/payments", json=body(amountCents=5))  # conflict
    client.post("/payments", json=body(idempotencyKey="k2", cardNumber=DECLINED_CARD))
    client.post("/payments", json=body(idempotencyKey="k3", cardNumber=APPROVED_CARD + "x"))

    assert caplog.records, "expected log lines"
    formatter = JsonFormatter()
    for record in caplog.records:
        line = formatter.format(record)  # the exact JSON written to stdout, fields included
        assert APPROVED_CARD not in line
        assert DECLINED_CARD not in line

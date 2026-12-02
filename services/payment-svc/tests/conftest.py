import uuid
from dataclasses import asdict
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from payment_svc.app import create_app
from payment_svc.repository import NewPayment, Payment


class FakeRepository:
    """In-memory stand-in for PostgresRepository, keyed like the real table."""

    def __init__(self) -> None:
        self.by_key: dict[str, Payment] = {}
        self.ping_error: Exception | None = None

    def insert_if_absent(self, new: NewPayment) -> Payment | None:
        if new.idempotency_key in self.by_key:
            return None  # same as ON CONFLICT DO NOTHING returning no row
        payment = Payment(id=str(uuid.uuid4()), created_at=datetime.now(UTC), **asdict(new))
        self.by_key[new.idempotency_key] = payment
        return payment

    def get_by_key(self, idempotency_key: str) -> Payment | None:
        return self.by_key.get(idempotency_key)

    def get_by_id(self, payment_id: str) -> Payment | None:
        return next((p for p in self.by_key.values() if p.id == payment_id), None)

    def ping(self) -> None:
        if self.ping_error is not None:
            raise self.ping_error


@pytest.fixture
def repo() -> FakeRepository:
    return FakeRepository()


@pytest.fixture
def client(repo: FakeRepository) -> TestClient:
    return TestClient(create_app(repo))

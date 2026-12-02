"""Runs against a real PostgreSQL; skipped unless TEST_DATABASE_URL is set (see README)."""

import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from payment_svc.app import create_app
from payment_svc.repository import PostgresRepository

DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")

pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
def pool():
    with ConnectionPool(DATABASE_URL, min_size=2, max_size=4) as pool:
        PostgresRepository(pool).ensure_schema(timeout=10)
        yield pool


def test_concurrent_requests_with_same_key_store_one_row(pool: ConnectionPool) -> None:
    app = create_app(PostgresRepository(pool))
    key = f"it-{uuid.uuid4()}"
    body = {
        "idempotencyKey": key,
        "bookingId": key,
        "userId": "user-1",
        "amountCents": 80000,
        "currency": "BDT",
        "cardNumber": "4111111111111111",
    }
    start_together = threading.Barrier(2)

    def post():
        with TestClient(app) as client:
            start_together.wait()  # both threads send at the same moment
            return client.post("/payments", json=body)

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(lambda _: post(), range(2)))

        assert sorted(r.status_code for r in responses) == [200, 201]
        assert responses[0].json() == responses[1].json()
        with pool.connection() as conn:
            count = conn.execute(
                "SELECT count(*) FROM payments WHERE idempotency_key = %s", (key,)
            ).fetchone()[0]
        assert count == 1
    finally:
        with pool.connection() as conn:
            conn.execute("DELETE FROM payments WHERE idempotency_key = %s", (key,))

"""PostgreSQL access for the payments table (database "payments", ARCHITECTURE.md §2.5)."""

from dataclasses import dataclass
from datetime import datetime

# The rule below warns about Python < 3.7; this service runs on 3.14 only.
# nosemgrep: python.lang.compatibility.python37.python37-compatibility-importlib2
from importlib import resources
from typing import Protocol

from psycopg.rows import class_row
from psycopg_pool import ConnectionPool

PING_TIMEOUT_SECONDS = 2  # bounds /readyz while waiting for a pooled connection


@dataclass(frozen=True)
class NewPayment:
    """A payment to insert. Holds only the last 4 card digits, never the full number."""

    idempotency_key: str
    booking_id: str
    user_id: str
    amount_cents: int
    currency: str
    card_last4: str
    status: str


@dataclass(frozen=True)
class Payment:
    """One row of the payments table."""

    id: str
    idempotency_key: str
    booking_id: str
    user_id: str
    amount_cents: int
    currency: str
    card_last4: str
    status: str
    created_at: datetime


class PaymentRepository(Protocol):
    """The database access the endpoints need. PostgresRepository implements it;
    unit tests use an in-memory fake."""

    def insert_if_absent(self, new: NewPayment) -> Payment | None: ...
    def get_by_key(self, idempotency_key: str) -> Payment | None: ...
    def get_by_id(self, payment_id: str) -> Payment | None: ...
    def ping(self) -> None: ...


_COLUMNS = (
    "id::text, idempotency_key, booking_id, user_id, amount_cents, currency,"
    " card_last4, status, created_at"
)
_SELECT_BY_KEY = f"SELECT {_COLUMNS} FROM payments WHERE idempotency_key = %s"
_SELECT_BY_ID = f"SELECT {_COLUMNS} FROM payments WHERE id = %s"


class PostgresRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def ensure_schema(self, timeout: float) -> None:
        """Create the table if it does not exist yet (ADR-035)."""
        schema = resources.files("payment_svc").joinpath("schema.sql").read_text("utf-8")
        with self._pool.connection(timeout=timeout) as conn:
            conn.execute(schema)

    def ping(self) -> None:
        """Raise if the database does not answer (used by /readyz)."""
        with self._pool.connection(timeout=PING_TIMEOUT_SECONDS) as conn:
            conn.execute("SELECT 1")

    def insert_if_absent(self, new: NewPayment) -> Payment | None:
        """Insert the payment, or do nothing if its idempotency key already exists.

        Returns the new row, or None when the key was taken. The UNIQUE constraint
        decides, so two requests arriving together can never both insert.
        """
        with self._pool.connection() as conn, conn.cursor(row_factory=class_row(Payment)) as cur:
            cur.execute(
                "INSERT INTO payments (idempotency_key, booking_id, user_id, amount_cents,"
                " currency, card_last4, status) VALUES (%s, %s, %s, %s, %s, %s, %s)"
                f" ON CONFLICT (idempotency_key) DO NOTHING RETURNING {_COLUMNS}",
                (
                    new.idempotency_key,
                    new.booking_id,
                    new.user_id,
                    new.amount_cents,
                    new.currency,
                    new.card_last4,
                    new.status,
                ),
            )
            return cur.fetchone()

    def get_by_key(self, idempotency_key: str) -> Payment | None:
        return self._get_one(_SELECT_BY_KEY, idempotency_key)

    def get_by_id(self, payment_id: str) -> Payment | None:
        # The caller has checked that payment_id is a valid UUID.
        return self._get_one(_SELECT_BY_ID, payment_id)

    def _get_one(self, query: str, arg: str) -> Payment | None:
        # query is one of the two fixed strings above; the value goes in as a parameter.
        with self._pool.connection() as conn, conn.cursor(row_factory=class_row(Payment)) as cur:
            cur.execute(query, (arg,))
            return cur.fetchone()

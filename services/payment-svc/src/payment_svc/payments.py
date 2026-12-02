"""Request/response bodies and the mock payment rules (ADR-009)."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StrictInt, StringConstraints

from payment_svc.repository import NewPayment, Payment

DECLINED_TEST_CARD = "4000000000000002"

# Leading/trailing spaces are removed before the length check, so "  " is rejected.
Id = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class CreatePaymentRequest(BaseModel):
    idempotencyKey: Id
    bookingId: Id
    userId: Id
    amountCents: StrictInt = Field(gt=0)  # StrictInt rejects "100" and 1.5
    currency: Literal["BDT"]
    # [0-9] rather than \d, which would also accept non-ASCII digits.
    cardNumber: str = Field(pattern=r"^[0-9]{13,19}$")


class CreatePaymentResponse(BaseModel):
    paymentId: str
    status: str


class PaymentResponse(BaseModel):
    paymentId: str
    bookingId: str
    userId: str
    amountCents: int
    currency: str
    cardLast4: str
    status: str
    createdAt: datetime

    @classmethod
    def from_payment(cls, p: Payment) -> PaymentResponse:
        return cls(
            paymentId=p.id,
            bookingId=p.booking_id,
            userId=p.user_id,
            amountCents=p.amount_cents,
            currency=p.currency,
            cardLast4=p.card_last4,
            status=p.status,
            createdAt=p.created_at,
        )


def decide(card_number: str) -> str:
    """Mock rule: every card is approved except the test card."""
    return "DECLINED" if card_number == DECLINED_TEST_CARD else "APPROVED"


def to_new_payment(req: CreatePaymentRequest) -> NewPayment:
    """Keep only what may be stored: the last 4 digits, not the card number."""
    return NewPayment(
        idempotency_key=req.idempotencyKey,
        booking_id=req.bookingId,
        user_id=req.userId,
        amount_cents=req.amountCents,
        currency=req.currency,
        card_last4=req.cardNumber[-4:],
        status=decide(req.cardNumber),
    )


def same_request(stored: Payment, new: NewPayment) -> bool:
    """Is a repeated request the same as the stored one?

    Only the last 4 card digits are stored, so another card with the same last
    4 digits counts as the same request.
    """
    return (
        stored.booking_id == new.booking_id
        and stored.user_id == new.user_id
        and stored.amount_cents == new.amount_cents
        and stored.currency == new.currency
        and stored.card_last4 == new.card_last4
    )

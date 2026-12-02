"""The booking.confirmed event (ARCHITECTURE.md §2.5) and its validation."""

import json
from dataclasses import dataclass
from datetime import datetime

EVENT_TYPE = "booking.confirmed"

# Every field of the event must be present. These must be non-empty strings.
STRING_FIELDS = (
    "eventId",
    "eventType",
    "occurredAt",
    "bookingId",
    "userId",
    "email",
    "movieTitle",
    "showStartsAt",
    "currency",
)


class InvalidEvent(Exception):
    """The message can never be processed: it goes to the dead-letter queue."""


@dataclass(frozen=True)
class BookingConfirmed:
    """The fields the e-ticket needs."""

    event_id: str
    booking_id: str
    email: str
    movie_title: str
    show_starts_at: datetime  # always has a UTC offset
    seats: tuple[str, ...]
    amount_cents: int
    currency: str


def parse_event(body: bytes) -> BookingConfirmed:
    """Turn a message body into a BookingConfirmed, or raise InvalidEvent.

    Error messages name the field only, never its value, because they are logged
    and the value could be the customer's email address.
    """
    try:
        data = json.loads(body)
    except ValueError:  # bad JSON and bad UTF-8 are both ValueErrors
        raise InvalidEvent("body is not valid JSON") from None
    if not isinstance(data, dict):
        raise InvalidEvent("body is not a JSON object")

    for field in STRING_FIELDS:
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise InvalidEvent(f"missing or empty field: {field}")
        # A line break in a value would let it add its own email headers.
        if "\r" in value or "\n" in value:
            raise InvalidEvent(f"line break in field: {field}")

    if data["eventType"] != EVENT_TYPE:
        raise InvalidEvent("eventType is not booking.confirmed")
    if "@" not in data["email"]:
        raise InvalidEvent("email has no @")

    seats = data.get("seats")
    if not isinstance(seats, list) or not seats:
        raise InvalidEvent("missing or empty field: seats")
    if not all(isinstance(seat, str) and seat for seat in seats):
        raise InvalidEvent("seats must be non-empty strings")

    amount = data.get("amountCents")
    # bool is a subclass of int in Python, so true/false must be excluded by hand.
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise InvalidEvent("amountCents must be a non-negative integer")

    try:
        starts_at = datetime.fromisoformat(data["showStartsAt"])
    except ValueError:
        raise InvalidEvent("showStartsAt is not an ISO 8601 time") from None
    if starts_at.tzinfo is None:
        raise InvalidEvent("showStartsAt has no UTC offset")

    return BookingConfirmed(
        event_id=data["eventId"],
        booking_id=data["bookingId"],
        email=data["email"],
        movie_title=data["movieTitle"],
        show_starts_at=starts_at,
        seats=tuple(seats),
        amount_cents=amount,
        currency=data["currency"],
    )

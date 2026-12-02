"""Unit tests: message handling, senders and e-ticket text, with fakes only
(no RabbitMQ, no SMTP server)."""

import json
import logging
import smtplib
from email.message import EmailMessage

import pytest

from notification_svc.consumer import handle_delivery
from notification_svc.event import parse_event
from notification_svc.handler import Handler, SeenEvents
from notification_svc.logs import JsonFormatter
from notification_svc.metrics import Metrics
from notification_svc.sender import LogSender, SendError, SmtpSender, build_sender
from notification_svc.ticket import mask_email, ticket_text

EMAIL = "fahim.customer@gmail.com"
MASKED = "f***@gmail.com"


def event_body(**changes: object) -> bytes:
    """A valid booking.confirmed body (ARCHITECTURE.md §2.5); keyword arguments
    replace fields, and a value of None removes the field."""
    event = {
        "eventId": "0b7c1a2e-1111-4c1e-9d1e-000000000001",
        "eventType": "booking.confirmed",
        "occurredAt": "2026-12-10T06:00:00Z",
        "bookingId": "5f0e8a4c-2222-4b6b-8f7e-000000000002",
        "userId": "9a1d3c5e-3333-4e2a-a1b2-000000000003",
        "email": EMAIL,
        "movieTitle": "The Long Night",
        "showStartsAt": "2026-12-10T18:00:00+06:00",
        "seats": ["C5", "C6"],
        "amountCents": 80000,
        "currency": "BDT",
    }
    event.update(changes)
    return json.dumps({k: v for k, v in event.items() if v is not None}).encode()


class FakeSender:
    def __init__(self, error: Exception | None = None) -> None:
        self.sent: list[str] = []
        self.error = error

    def send(self, event) -> None:
        if self.error is not None:
            raise self.error
        self.sent.append(event.event_id)


class FakeChannel:
    """Records what the consumer answered RabbitMQ."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def basic_ack(self, tag: int) -> None:
        self.calls.append(("ack", tag))

    def basic_reject(self, tag: int, requeue: bool) -> None:
        self.calls.append(("reject", tag, requeue))


class FakeSmtp:
    """Stands in for smtplib.SMTP: records messages, or fails with `error`."""

    sent: list[EmailMessage] = []
    error: Exception | None = None

    def __init__(self, host: str, port: int, timeout: float) -> None:
        if FakeSmtp.error is not None:
            raise FakeSmtp.error

    def __enter__(self) -> FakeSmtp:
        return self

    def __exit__(self, *exc: object) -> None:
        pass

    def send_message(self, msg: EmailMessage) -> None:
        FakeSmtp.sent.append(msg)


@pytest.fixture
def fake_smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSmtp]:
    FakeSmtp.sent, FakeSmtp.error = [], None
    monkeypatch.setattr(smtplib, "SMTP", FakeSmtp)
    return FakeSmtp


def deliver(handler: Handler, body: bytes, tag: int = 1) -> tuple[FakeChannel, list[float]]:
    channel, sleeps = FakeChannel(), []
    handle_delivery(channel, tag, body, handler, sleeps.append)
    return channel, sleeps


def count(metrics: Metrics, result: str) -> float:
    return metrics.registry.get_sample_value("notifications_total", {"result": result})


def test_valid_event_is_sent_and_acked() -> None:
    sender, metrics = FakeSender(), Metrics()
    channel, _ = deliver(Handler(sender, metrics, SeenEvents()), event_body(), tag=7)
    assert sender.sent == ["0b7c1a2e-1111-4c1e-9d1e-000000000001"]
    assert channel.calls == [("ack", 7)]
    assert count(metrics, "sent") == 1


def test_duplicate_event_is_acked_without_sending() -> None:
    sender, metrics = FakeSender(), Metrics()
    handler = Handler(sender, metrics, SeenEvents())
    deliver(handler, event_body(), tag=1)
    channel, _ = deliver(handler, event_body(), tag=2)
    assert len(sender.sent) == 1
    assert channel.calls == [("ack", 2)]
    assert count(metrics, "duplicate") == 1


@pytest.mark.parametrize(
    "body",
    [
        b"not json {",
        b"\xff\xfe",  # not UTF-8
        b"[1, 2]",  # JSON, but not an object
        event_body(eventId=None),
        event_body(email=None),
        event_body(seats=[]),
        event_body(amountCents="800"),
        event_body(amountCents=True),
        event_body(showStartsAt="tomorrow"),
        event_body(showStartsAt="2026-12-10T18:00:00"),  # no offset
        event_body(eventType="booking.cancelled"),
        event_body(movieTitle="Film\r\nBcc: someone@example.com"),
    ],
)
def test_invalid_event_is_rejected_without_requeue(body: bytes) -> None:
    sender, metrics = FakeSender(), Metrics()
    channel, sleeps = deliver(Handler(sender, metrics, SeenEvents()), body, tag=3)
    assert channel.calls == [("reject", 3, False)]
    assert sender.sent == []
    assert sleeps == []
    assert count(metrics, "rejected") == 1


def test_smtp_failure_waits_then_returns_the_message_with_requeue(
    fake_smtp: type[FakeSmtp],
) -> None:
    fake_smtp.error = ConnectionRefusedError(10061, "connection refused")
    metrics, seen = Metrics(), SeenEvents()
    handler = Handler(SmtpSender("localhost", 1025, "tickets@matinee.local"), metrics, seen)

    channel, sleeps = deliver(handler, event_body(), tag=4)
    # reject + requeue (not nack): only a reject counts towards x-delivery-limit
    assert channel.calls == [("reject", 4, True)]
    assert sleeps == [2.0]
    assert count(metrics, "failed") == 1

    # Not marked as seen, so the redelivery is sent once SMTP works again.
    fake_smtp.error = None
    channel, _ = deliver(handler, event_body(), tag=5)
    assert channel.calls == [("ack", 5)]
    assert len(fake_smtp.sent) == 1


def test_smtp_sender_builds_plain_text_email(fake_smtp: type[FakeSmtp]) -> None:
    SmtpSender("localhost", 1025, "tickets@matinee.local").send(parse_event(event_body()))
    msg = fake_smtp.sent[0]
    assert msg["To"] == EMAIL
    assert msg["From"] == "tickets@matinee.local"
    assert msg["Subject"] == "Your Matinee e-ticket: The Long Night"
    assert msg.get_content_type() == "text/plain"
    assert "Seats:    C5, C6" in msg.get_content()


def test_email_text_has_dhaka_time_seats_and_amount() -> None:
    # 12:00 UTC is 18:00 in Dhaka (UTC+06:00), whatever offset the event uses.
    text = ticket_text(parse_event(event_body(showStartsAt="2026-12-10T12:00:00Z")))
    assert "Show:     Thu 10 Dec 2026, 18:00 (Asia/Dhaka)" in text
    assert "Seats:    C5, C6" in text
    assert "Amount:   BDT 800.00" in text
    assert "Booking:  5f0e8a4c-2222-4b6b-8f7e-000000000002" in text

    big = ticket_text(parse_event(event_body(amountCents=123456705)))
    assert "Amount:   BDT 1,234,567.05" in big


def test_no_smtp_host_means_one_log_line_instead_of_email(
    caplog: pytest.LogCaptureFixture, fake_smtp: type[FakeSmtp]
) -> None:
    sender = build_sender({"SMTP_PORT": "1025"})  # SMTP_HOST unset, as in PROD
    assert isinstance(sender, LogSender)

    with caplog.at_level(logging.INFO, logger="notification_svc"):
        sender.send(parse_event(event_body()))
    assert fake_smtp.sent == []
    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert record.getMessage() == "e-ticket (log delivery)"
    assert record.fields["to"] == MASKED
    assert record.fields["seats"] == ["C5", "C6"]
    assert record.fields["amount"] == "BDT 800.00"


def test_build_sender_uses_smtp_when_host_is_set() -> None:
    sender = build_sender({"SMTP_HOST": "localhost"})
    assert isinstance(sender, SmtpSender)
    assert (sender.port, sender.from_addr) == (1025, "tickets@matinee.local")
    sender = build_sender({"SMTP_HOST": "mail", "SMTP_PORT": "25", "NOTIFY_FROM": "a@b.c"})
    assert (sender.host, sender.port, sender.from_addr) == ("mail", 25, "a@b.c")


def test_full_email_address_never_appears_in_logs(
    caplog: pytest.LogCaptureFixture, fake_smtp: type[FakeSmtp]
) -> None:
    with caplog.at_level(logging.DEBUG):
        # sent (log delivery and SMTP), duplicate, rejected
        log_handler = Handler(LogSender(), Metrics(), SeenEvents())
        deliver(log_handler, event_body())
        deliver(log_handler, event_body())
        deliver(log_handler, event_body(amountCents=-1))
        deliver(Handler(SmtpSender("h", 1, "f@x"), Metrics(), SeenEvents()), event_body())
        # failed, with an smtplib error whose text quotes the recipient
        fake_smtp.error = smtplib.SMTPRecipientsRefused({EMAIL: (550, b"mailbox unavailable")})
        deliver(Handler(SmtpSender("h", 1, "f@x"), Metrics(), SeenEvents()), event_body())

    lines = [JsonFormatter().format(record) for record in caplog.records]
    assert len(lines) == 6
    output = "\n".join(lines)
    assert EMAIL not in output
    assert MASKED in output
    assert "SMTPRecipientsRefused" in output  # the error is still logged, masked


def test_send_error_text_masks_the_address(fake_smtp: type[FakeSmtp]) -> None:
    fake_smtp.error = smtplib.SMTPRecipientsRefused({EMAIL: (550, b"no")})
    with pytest.raises(SendError) as info:
        SmtpSender("h", 1, "f@x").send(parse_event(event_body()))
    assert EMAIL not in str(info.value)
    assert info.value.__cause__ is None and info.value.__suppress_context__


@pytest.mark.parametrize(
    ("email", "masked"),
    [("fahim@gmail.com", "f***@gmail.com"), ("a@b.c", "a***@b.c"), ("@x.com", "***"), ("x", "***")],
)
def test_mask_email(email: str, masked: str) -> None:
    assert mask_email(email) == masked


def test_seen_events_forgets_the_oldest_beyond_the_limit() -> None:
    seen = SeenEvents(limit=2)
    for event_id in ("a", "b", "c"):
        seen.add(event_id)
    assert "a" not in seen
    assert "b" in seen and "c" in seen

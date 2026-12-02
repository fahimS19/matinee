"""Delivering the e-ticket: by email (SMTP, Mailpit in DEV) or as a log line (PROD)."""

import logging
import smtplib
from collections.abc import Mapping
from email.message import EmailMessage
from typing import Protocol

from notification_svc.event import BookingConfirmed
from notification_svc.ticket import format_amount, mask_email, ticket_subject, ticket_text

DEFAULT_SMTP_PORT = 1025  # Mailpit's SMTP port; the only SMTP server Matinee uses
DEFAULT_FROM = "tickets@matinee.local"
SMTP_TIMEOUT_SECONDS = 10

logger = logging.getLogger("notification_svc")


class SendError(Exception):
    """Delivery failed but may work later (e.g. SMTP server down): retry the message."""


class Sender(Protocol):
    def send(self, event: BookingConfirmed) -> None: ...


class SmtpSender:
    """Plain-text email over SMTP without login or TLS: Mailpit needs neither."""

    def __init__(self, host: str, port: int, from_addr: str) -> None:
        self.host = host
        self.port = port
        self.from_addr = from_addr

    def send(self, event: BookingConfirmed) -> None:
        msg = EmailMessage()
        msg["From"] = self.from_addr
        msg["To"] = event.email
        msg["Subject"] = ticket_subject(event)
        msg.set_content(ticket_text(event))
        try:
            with smtplib.SMTP(self.host, self.port, timeout=SMTP_TIMEOUT_SECONDS) as smtp:
                smtp.send_message(msg)
        except (smtplib.SMTPException, OSError) as err:
            # smtplib errors can quote the recipient (e.g. SMTPRecipientsRefused),
            # and this text gets logged, so the address is masked. "from None"
            # drops the original exception for the same reason.
            text = f"{type(err).__name__}: {err}".replace(event.email, mask_email(event.email))
            raise SendError(text) from None


class LogSender:
    """PROD has no mail server: the e-ticket becomes one structured log line."""

    def send(self, event: BookingConfirmed) -> None:
        logger.info(
            "e-ticket (log delivery)",
            extra={
                "fields": {
                    "event_id": event.event_id,
                    "booking_id": event.booking_id,
                    "to": mask_email(event.email),
                    "movie_title": event.movie_title,
                    "show_starts_at": event.show_starts_at.isoformat(),
                    "seats": list(event.seats),
                    "amount": format_amount(event.amount_cents, event.currency),
                }
            },
        )


def build_sender(env: Mapping[str, str]) -> Sender:
    """SMTP when SMTP_HOST is set, otherwise the log line."""
    host = env.get("SMTP_HOST", "")
    if not host:
        return LogSender()
    port = int(env.get("SMTP_PORT") or DEFAULT_SMTP_PORT)
    return SmtpSender(host, port, env.get("NOTIFY_FROM") or DEFAULT_FROM)

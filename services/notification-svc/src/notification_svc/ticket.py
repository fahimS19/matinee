"""E-ticket text and email masking."""

from datetime import timedelta, timezone

from notification_svc.event import BookingConfirmed

# Asia/Dhaka is UTC+06:00 all year (no daylight saving since 2009), the same
# definition catalog-svc uses. A fixed offset needs no time-zone database,
# which Windows and slim container images don't always have.
DHAKA = timezone(timedelta(hours=6), "Asia/Dhaka")


def mask_email(email: str) -> str:
    """f***@gmail.com: enough to tell addresses apart in logs, not enough to reveal one."""
    local, at, domain = email.partition("@")
    if not at or not local:
        return "***"
    return f"{local[0]}***@{domain}"


def format_amount(amount_cents: int, currency: str) -> str:
    """80000, BDT → "BDT 800.00". Integer maths, so no float rounding."""
    return f"{currency} {amount_cents // 100:,}.{amount_cents % 100:02d}"


def ticket_subject(event: BookingConfirmed) -> str:
    return f"Your Matinee e-ticket: {event.movie_title}"


def ticket_text(event: BookingConfirmed) -> str:
    show_time = event.show_starts_at.astimezone(DHAKA).strftime("%a %d %b %Y, %H:%M")
    return (
        "Thank you for booking with Matinee.\n"
        "\n"
        f"Movie:    {event.movie_title}\n"
        f"Show:     {show_time} (Asia/Dhaka)\n"
        f"Seats:    {', '.join(event.seats)}\n"
        f"Amount:   {format_amount(event.amount_cents, event.currency)}\n"
        f"Booking:  {event.booking_id}\n"
        "\n"
        "Show this email at the entrance.\n"
    )

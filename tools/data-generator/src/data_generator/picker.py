"""Pure choices: days, shows, seats, what the customer will do. No I/O, so easy to test."""

import random
from datetime import datetime, timedelta, timezone
from typing import Any

# Asia/Dhaka is UTC+06:00 all year (no daylight saving), the same fixed offset
# catalog-svc uses for its `date` parameter. No time-zone database is needed.
DHAKA = timezone(timedelta(hours=6), "Asia/Dhaka")

DAYS_AHEAD = 7  # today and the next 6 days, like the frontend's day picker
MAX_SEATS = 4  # a customer books 1–4 seats (booking-svc allows up to 6)
EVENING_FROM_HOUR = 17  # catalog seed: the evening price starts at 17:00
EVENING_WEIGHT = 3  # an evening show is picked 3 times as often as an earlier one
# booking-svc refuses holds for a show that has started; leave time for the flow.
START_MARGIN = timedelta(minutes=5)

PAY = "pay"
DECLINE = "decline"
ABANDON = "abandon"


def dhaka_day(now: datetime, offset: int) -> str:
    """The Dhaka calendar day `offset` days after `now`, as YYYY-MM-DD."""
    return (now.astimezone(DHAKA) + timedelta(days=offset)).strftime("%Y-%m-%d")


def parse_time(value: str) -> datetime:
    """ISO 8601 from the API, e.g. 2026-12-03T12:30:00.000Z."""
    return datetime.fromisoformat(value)


def bookable_shows(shows: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """Shows that start late enough to still be held and paid for."""
    return [s for s in shows if parse_time(s["startsAt"]) > now + START_MARGIN]


def is_evening(show: dict[str, Any]) -> bool:
    return parse_time(show["startsAt"]).astimezone(DHAKA).hour >= EVENING_FROM_HOUR


def pick_show(rng: random.Random, shows: list[dict[str, Any]]) -> dict[str, Any]:
    weights = [EVENING_WEIGHT if is_evening(s) else 1 for s in shows]
    return rng.choices(shows, weights=weights)[0]


def seat_runs(seat_map: dict[str, Any], count: int) -> list[list[str]]:
    """Every group of `count` side-by-side AVAILABLE seats in one row.

    Seat ids are row letter + number (A1 … H10); the layout gives rows and seats per row.
    """
    states = {seat["id"]: seat["state"] for seat in seat_map["seats"]}
    layout = seat_map["layout"]
    runs = []
    for r in range(layout["rows"]):
        letter = chr(ord("A") + r)
        row = [f"{letter}{n}" for n in range(1, layout["seatsPerRow"] + 1)]
        for start in range(len(row) - count + 1):
            group = row[start : start + count]
            if all(states.get(seat) == "AVAILABLE" for seat in group):
                runs.append(group)
    return runs


def pick_seats(rng: random.Random, seat_map: dict[str, Any]) -> list[str]:
    """1–4 adjacent free seats. If the wanted number is not free side by side,
    settle for fewer, like a real customer would. [] when nothing is free."""
    wanted = rng.randint(1, MAX_SEATS)
    for count in range(wanted, 0, -1):
        runs = seat_runs(seat_map, count)
        if runs:
            return rng.choice(runs)
    return []


def pick_intent(rng: random.Random, decline_rate: float, abandon_rate: float) -> str:
    """What this customer will do once the seats are held."""
    r = rng.random()
    if r < decline_rate:
        return DECLINE
    if r < decline_rate + abandon_rate:
        return ABANDON
    return PAY

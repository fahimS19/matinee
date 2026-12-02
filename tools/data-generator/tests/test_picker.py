import random
from datetime import UTC, datetime

from data_generator.picker import (
    ABANDON,
    DECLINE,
    PAY,
    bookable_shows,
    dhaka_day,
    is_evening,
    pick_intent,
    pick_seats,
    pick_show,
    seat_runs,
)


def seat_map(rows: int, per_row: int, taken: set[str] = frozenset()) -> dict:
    seats = [
        {
            "id": f"{chr(65 + r)}{n}",
            "state": "BOOKED" if f"{chr(65 + r)}{n}" in taken else "AVAILABLE",
        }
        for r in range(rows)
        for n in range(1, per_row + 1)
    ]
    return {"showId": "sh", "layout": {"rows": rows, "seatsPerRow": per_row}, "seats": seats}


def test_seat_runs_are_side_by_side_free_seats():
    # Row A: A1 A2 _ A4 A5 A6 (A3 taken)
    m = seat_map(1, 6, {"A3"})
    assert seat_runs(m, 2) == [["A1", "A2"], ["A4", "A5"], ["A5", "A6"]]
    assert seat_runs(m, 3) == [["A4", "A5", "A6"]]
    assert seat_runs(m, 4) == []


def test_seat_runs_never_cross_rows_and_respect_numeric_order():
    m = seat_map(2, 10)
    runs = seat_runs(m, 2)
    assert ["A10", "B1"] not in runs
    assert ["A9", "A10"] in runs


def test_pick_seats_settles_for_fewer_and_empty_when_full():
    rng = random.Random(1)
    # Only single free seats: A1 and A3.
    m = seat_map(1, 3, {"A2"})
    for _ in range(20):
        assert pick_seats(rng, m) in (["A1"], ["A3"])
    assert pick_seats(rng, seat_map(1, 2, {"A1", "A2"})) == []


def test_pick_seats_one_to_four():
    rng = random.Random(2)
    counts = {len(pick_seats(rng, seat_map(8, 10))) for _ in range(200)}
    assert counts == {1, 2, 3, 4}


def show(starts_at: str) -> dict:
    return {"id": starts_at, "startsAt": starts_at}


def test_dhaka_day_uses_utc_plus_six():
    late_utc = datetime(2026, 12, 2, 18, 30, tzinfo=UTC)  # 00:30 on 3 Dec in Dhaka
    assert dhaka_day(late_utc, 0) == "2026-12-03"
    assert dhaka_day(late_utc, 6) == "2026-12-09"


def test_bookable_shows_skip_started_and_about_to_start():
    now = datetime(2026, 12, 3, 4, 0, tzinfo=UTC)
    shows = [
        show("2026-12-03T03:00:00.000Z"),  # started
        show("2026-12-03T04:03:00.000Z"),  # in 3 minutes: too close
        show("2026-12-03T04:30:00.000Z"),
    ]
    assert [s["startsAt"] for s in bookable_shows(shows, now)] == ["2026-12-03T04:30:00.000Z"]


def test_evening_shows_are_picked_more_often():
    morning = show("2026-12-03T04:00:00.000Z")  # 10:00 Dhaka
    evening = show("2026-12-03T12:30:00.000Z")  # 18:30 Dhaka
    assert not is_evening(morning) and is_evening(evening)
    rng = random.Random(3)
    picks = [pick_show(rng, [morning, evening]) is evening for _ in range(4000)]
    assert abs(sum(picks) / 4000 - 0.75) < 0.03


def test_pick_intent_follows_rates():
    rng = random.Random(4)
    picks = [pick_intent(rng, 0.05, 0.10) for _ in range(10000)]
    assert abs(picks.count(DECLINE) / 10000 - 0.05) < 0.01
    assert abs(picks.count(ABANDON) / 10000 - 0.10) < 0.01
    assert abs(picks.count(PAY) / 10000 - 0.85) < 0.01

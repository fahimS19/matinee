import logging
import threading
from datetime import timedelta

from fakes import NOW, FakeApi

from data_generator.api import ApiError
from data_generator.config import Config
from data_generator.generator import (
    CONFIRMED,
    ERROR,
    REJECTED,
    SEAT_TAKEN,
    STOPPED,
    Generator,
    Summary,
    exit_code,
)
from data_generator.logs import JsonFormatter
from data_generator.picker import DHAKA


def make(api: FakeApi, stop: threading.Event | None = None, **overrides) -> Generator:
    values = {
        "base_url": "http://fake",
        "bookings": 10,
        "new_users": 2,
        "seed": "test",
        "delay_min_ms": 0,
        "delay_max_ms": 0,
        "decline_rate": 0.0,
        "abandon_rate": 0.0,
    }
    values.update(overrides)
    return Generator(api, Config(**values), stop or threading.Event(), now=lambda: NOW)


def json_logs(caplog) -> str:
    """The log lines exactly as they would be printed (extra fields included)."""
    formatter = JsonFormatter()
    return "\n".join(formatter.format(r) for r in caplog.records)


def booked_seats(api: FakeApi) -> int:
    return sum(state == "BOOKED" for states in api.states.values() for state in states.values())


def test_holds_only_available_adjacent_seats_in_one_row():
    api = FakeApi()
    # Make the halls patchy so a careless picker would hit taken seats.
    for states in api.states.values():
        for i, seat in enumerate(states):
            if i % 3 == 0:
                states[seat] = "BOOKED"
            elif i % 7 == 0:
                states[seat] = "HELD"
    summary = make(api, bookings=200).run()

    assert summary.outcomes[CONFIRMED] == 200
    assert api.hold_requests
    for seats, seen in api.hold_requests:
        assert 1 <= len(seats) <= 4
        assert all(seen[s] == "AVAILABLE" for s in seats)
        assert len({s[0] for s in seats}) == 1  # one row
        numbers = [int(s[1:]) for s in seats]
        assert numbers == list(range(numbers[0], numbers[0] + len(numbers)))  # side by side


def test_seat_counts_cover_one_to_four():
    api = FakeApi()
    make(api, bookings=200).run()
    assert {len(seats) for seats, _ in api.hold_requests} == {1, 2, 3, 4}


def test_outcome_mix_follows_the_rates():
    api = FakeApi()
    summary = make(api, bookings=2000, decline_rate=0.05, abandon_rate=0.10).run()

    assert summary.attempts == 2000
    assert abs(summary.outcomes["declined"] / 2000 - 0.05) < 0.03
    assert abs(summary.outcomes["abandoned"] / 2000 - 0.10) < 0.03
    assert abs(summary.outcomes[CONFIRMED] / 2000 - 0.85) < 0.03
    assert summary.outcomes[CONFIRMED] == api.bookings
    assert not api.holds  # declined and abandoned holds were all given back


def test_seat_taken_retries_three_times_then_gives_up():
    api = FakeApi()
    api.seat_taken_holds = 100
    summary = make(api, bookings=1).run()

    assert summary.outcomes[SEAT_TAKEN] == 1
    assert api.calls.count("create_hold") == 4  # first try + 3 retries
    assert api.calls.count("seat_map") == 4  # map read again before each retry
    assert exit_code(summary) == 0  # a business outcome, not a failure


def test_seat_taken_once_then_booked():
    api = FakeApi()
    api.seat_taken_holds = 1
    summary = make(api, bookings=1).run()

    assert summary.outcomes[CONFIRMED] == 1
    assert api.calls.count("create_hold") == 2


def test_day_without_shows_moves_to_another_day():
    api = FakeApi(day_offsets=(3,))  # only one day of the seven has shows
    gen = make(api, bookings=5)
    summary = gen.run()

    assert summary.outcomes[CONFIRMED] == 5
    assert len(gen.empty_days) == 6
    expected_day = NOW.astimezone(DHAKA).date() + timedelta(days=3)
    booked_shows = [sid for sid, states in api.states.items() if "BOOKED" in states.values()]
    assert booked_shows
    assert all(sid.startswith(f"sh-{expected_day.isoformat()}") for sid in booked_shows)


def test_no_shows_anywhere_stops_and_fails():
    api = FakeApi(day_offsets=())
    summary = make(api, bookings=5).run()

    assert summary.no_shows
    assert summary.attempts == 0
    assert exit_code(summary) == 1


def test_shows_that_already_started_are_not_booked():
    # 10:00 Dhaka: today's 10:00 show has started; only one day has shows.
    api = FakeApi(day_offsets=(0,), hours=(10,))
    summary = make(api, bookings=1).run()
    assert summary.no_shows


def test_summary_counts_add_up():
    api = FakeApi()
    summary = make(api, bookings=50, decline_rate=0.2, abandon_rate=0.2).run()
    fields = summary.as_fields()

    assert fields["attempts"] == 50
    assert sum(fields["outcomes"].values()) == 50
    assert fields["users_created"] == 2
    assert fields["exit_code"] == 0
    assert booked_seats(api) > 0


def test_exit_code_rule():
    def summary(attempts: int, errors: int, **other: int) -> Summary:
        s = Summary(attempts=attempts)
        s.outcomes[ERROR] = errors
        s.outcomes.update(other)
        return s

    assert exit_code(summary(10, 5)) == 0  # exactly half: still 0
    assert exit_code(summary(10, 6)) == 1  # more than half
    assert exit_code(summary(10, 0, declined=6, seat_taken=4)) == 0
    assert exit_code(summary(0, 0)) == 0
    assert exit_code(Summary(no_users=True)) == 1


def test_5xx_and_network_errors_fail_the_run():
    api = FakeApi()
    api.failures["seat_map"] = ApiError(503, "DEPENDENCY_UNAVAILABLE", "", "rid")
    summary = make(api, bookings=4).run()
    assert summary.outcomes[ERROR] == 4
    assert exit_code(summary) == 1

    api = FakeApi()
    api.failures["list_movies"] = ApiError(0, "NETWORK_ERROR", "refused", "rid")
    assert exit_code(make(api, bookings=4).run()) == 1


def test_unexpected_4xx_is_not_a_failure():
    api = FakeApi()
    api.failures["create_hold"] = ApiError(400, "VALIDATION_ERROR", "show started", "rid")
    summary = make(api, bookings=3).run()
    assert summary.outcomes[REJECTED] == 3
    assert exit_code(summary) == 0


def test_error_after_hold_releases_the_hold():
    api = FakeApi()
    api.failures["create_booking"] = ApiError(503, "DEPENDENCY_UNAVAILABLE", "", "rid")
    make(api, bookings=3).run()
    assert not api.holds
    assert api.calls.count("release_hold") == 3


def test_stop_releases_the_open_hold_and_ends_the_run():
    api = FakeApi()
    stop = threading.Event()
    api.hooks["create_hold"] = stop.set  # SIGTERM arrives while the hold call runs
    summary = make(api, stop, bookings=10).run()

    assert summary.stopped_early
    assert summary.attempts == 1
    assert summary.outcomes[STOPPED] == 1
    assert "create_booking" not in api.calls  # stopped after the current action
    assert api.calls[-1] == "release_hold"
    assert not api.holds
    assert exit_code(summary) == 0


def test_users_are_registered_with_random_credentials():
    api = FakeApi()
    gen = make(api, new_users=3, bookings=0)
    gen.run()

    emails = [u.email for u in gen.users]
    assert len(set(emails)) == 3
    assert all(e.startswith("gen-") and e.endswith("@example.com") for e in emails)
    assert len({u.password for u in gen.users}) == 3
    assert all(len(u.password) >= 8 for u in gen.users)
    assert api.calls.count("login") == 3
    assert "password" not in repr(gen.users[0]) and gen.users[0].password not in repr(gen.users[0])


def test_no_user_created_fails_the_run():
    api = FakeApi()
    api.failures["register"] = ApiError(503, "INTERNAL", "", "rid")
    summary = make(api).run()
    assert summary.no_users
    assert summary.attempts == 0
    assert exit_code(summary) == 1


def test_relogin_when_the_token_is_about_to_expire():
    api = FakeApi()
    api.token_lifetime = timedelta(seconds=30)
    make(api, new_users=1, bookings=3).run()
    assert api.calls.count("login") == 1 + 3


def test_logs_never_contain_passwords_cards_or_full_emails(caplog):
    caplog.set_level(logging.DEBUG)
    api = FakeApi()
    make(api, bookings=40, decline_rate=0.5, abandon_rate=0.1).run()
    text = json_logs(caplog)

    assert api.passwords
    for email, password in api.passwords.items():
        assert password not in text
        assert email not in text
    assert "4111111111111111" not in text
    assert "4000000000000002" not in text
    assert '"card_last4": "0002"' in text  # the last 4 digits are enough to tell them apart
    assert '"user": "g***@example.com"' in text


def test_same_seed_makes_the_same_choices(caplog):
    caplog.set_level(logging.INFO)

    def choices(seed: str) -> list[tuple]:
        caplog.clear()
        make(FakeApi(), seed=seed, bookings=15, decline_rate=0.2, abandon_rate=0.2).run()
        attempts = [r.fields for r in caplog.records if r.getMessage() == "booking attempt"]
        return [(f["show_id"], f["seats"], f["outcome"]) for f in attempts]

    assert choices("a") == choices("a")
    assert choices("a") != choices("b")

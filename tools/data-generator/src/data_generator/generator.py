"""The customer flow: register users, then book (or decline, or abandon) like people do."""

import logging
import random
import secrets
import threading
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from data_generator.api import Api, ApiError
from data_generator.config import Config
from data_generator.logs import mask_email
from data_generator.picker import (
    ABANDON,
    DAYS_AHEAD,
    DECLINE,
    bookable_shows,
    dhaka_day,
    parse_time,
    pick_intent,
    pick_seats,
    pick_show,
)

# Test cards of the mock payment (ARCHITECTURE.md §2.4): only 4000000000000002 is declined.
APPROVE_CARD = "4111111111111111"
DECLINE_CARD = "4000000000000002"
MAX_SEAT_TAKEN_RETRIES = 3
# Log in again when the token (60 min) has less than this left.
RELOGIN_BEFORE = timedelta(seconds=60)
NAMES = ["Ana", "Rafi", "Nusrat", "Tanvir", "Mitu", "Arif", "Sadia", "Imran", "Lima", "Zahid"]

# Every way an attempt can end. Only "error" (5xx or no answer) is a failure.
CONFIRMED = "confirmed"
DECLINED = "declined"
ABANDONED = "abandoned"
SEAT_TAKEN = "seat_taken"
HOLD_EXPIRED = "hold_expired"
SOLD_OUT = "sold_out"
REJECTED = "rejected"
ERROR = "error"
STOPPED = "stopped"
OUTCOMES = (
    CONFIRMED,
    DECLINED,
    ABANDONED,
    SEAT_TAKEN,
    HOLD_EXPIRED,
    SOLD_OUT,
    REJECTED,
    ERROR,
    STOPPED,
)

logger = logging.getLogger("data_generator")


class Stopped(Exception):
    """SIGTERM/SIGINT arrived: stop before the next action."""


class NoShows(Exception):
    """No bookable show on any of the next 7 days."""


@dataclass
class User:
    email: str
    password: str = field(repr=False)  # in memory only, never logged or written anywhere
    name: str
    token: str = field(default="", repr=False)
    expires_at: datetime | None = None


@dataclass
class Summary:
    attempts: int = 0
    outcomes: Counter[str] = field(default_factory=Counter)
    users_created: int = 0
    duration_s: float = 0.0
    stopped_early: bool = False
    no_users: bool = False
    no_shows: bool = False

    def as_fields(self) -> dict[str, Any]:
        return {
            "attempts": self.attempts,
            "outcomes": {name: self.outcomes[name] for name in OUTCOMES},
            "users_created": self.users_created,
            "duration_s": round(self.duration_s, 1),
            "stopped_early": self.stopped_early,
            "no_users": self.no_users,
            "no_shows": self.no_shows,
            "exit_code": exit_code(self),
        }


def exit_code(summary: Summary) -> int:
    """1 when the run could not do its job, so the CronJob fails and alerting sees it.

    Business outcomes (declined, seat taken, …) never count; only 5xx / no answer do.
    """
    if summary.no_users or summary.no_shows:
        return 1
    if summary.outcomes[ERROR] * 2 > summary.attempts:
        return 1
    return 0


class Generator:
    def __init__(
        self,
        api: Api,
        config: Config,
        stop: threading.Event,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.api = api
        self.config = config
        self.stop = stop
        self.now = now
        self.users: list[User] = []
        self.empty_days: set[str] = set()
        self.open_hold: tuple[User, str] | None = None  # (owner, holdId) not yet paid or released
        self.summary = Summary()

    def _rng(self, label: str) -> random.Random:
        """One random generator per attempt (and one for the users), so with SEED set,
        attempt 4 makes the same choices whatever happened in attempt 3."""
        if self.config.seed is None:
            return random.Random()
        return random.Random(f"{self.config.seed}:{label}")

    def _pause(self, rng: random.Random) -> None:
        """A customer's pause between actions; SIGTERM ends it at once."""
        delay = rng.uniform(self.config.delay_min_ms, self.config.delay_max_ms) / 1000
        if self.stop.wait(delay):
            raise Stopped

    # --- the run -------------------------------------------------------------

    def run(self) -> Summary:
        started = time.monotonic()
        try:
            self._create_users()
            if not self.users:
                self.summary.no_users = True
                logger.error("no user could be registered and logged in")
            else:
                for n in range(1, self.config.bookings + 1):
                    self._attempt(n)
        except Stopped:
            self.summary.stopped_early = True
            logger.info("stop requested, finishing")
        except NoShows:
            self.summary.no_shows = True
            logger.error("no shows in the next 7 days (has the catalog seed run?), stopping")
        self.summary.duration_s = time.monotonic() - started
        return self.summary

    def _create_users(self) -> None:
        rng = self._rng("users")
        for _ in range(self.config.new_users):
            self._pause(rng)
            # Email and password come from `secrets`, never from SEED: a second run with
            # the same SEED must not try to register the same email again.
            user = User(
                email=f"gen-{secrets.token_hex(6)}@example.com",
                password=secrets.token_urlsafe(18),
                name=rng.choice(NAMES),
            )
            try:
                self.api.register(user.email, user.password, user.name)
                self._login(user)
            except ApiError as e:
                fields = {"user": mask_email(user.email), "code": e.code, "status": e.status}
                logger.warning("user not created", extra={"fields": fields | _ids(e)})
                continue
            self.users.append(user)
            self.summary.users_created += 1
            logger.info("user created", extra={"fields": {"user": mask_email(user.email)}})

    def _login(self, user: User) -> None:
        result = self.api.login(user.email, user.password)
        user.token = result["token"]
        user.expires_at = parse_time(result["expiresAt"])

    # --- one booking attempt -------------------------------------------------

    def _attempt(self, n: int) -> None:
        rng = self._rng(f"attempt-{n}")
        user = rng.choice(self.users)
        intent = pick_intent(rng, self.config.decline_rate, self.config.abandon_rate)
        record: dict[str, Any] = {"attempt": n, "user": mask_email(user.email), "intent": intent}
        level = logging.INFO
        try:
            if user.expires_at is None or user.expires_at - self.now() < RELOGIN_BEFORE:
                self._pause(rng)
                self._login(user)
            outcome = self._book(rng, user, intent, record)
        except ApiError as e:
            outcome = ERROR if e.is_failure else REJECTED
            level = logging.ERROR if e.is_failure else logging.WARNING
            record |= {"code": e.code, "status": e.status} | _ids(e)
        except Stopped:
            outcome = STOPPED
            self._count(record, outcome, logging.INFO)
            raise
        finally:
            self._release_open_hold()
        self._count(record, outcome, level)

    def _count(self, record: dict[str, Any], outcome: str, level: int) -> None:
        self.summary.attempts += 1
        self.summary.outcomes[outcome] += 1
        logger.log(level, "booking attempt", extra={"fields": record | {"outcome": outcome}})

    def _choose_show(self, rng: random.Random, record: dict[str, Any]) -> dict[str, Any]:
        """A day, a movie and a show, like browsing: if the movie has no show left that
        day, try the other movies; if no movie has one, try another day."""
        self._pause(rng)
        movies = self.api.list_movies()
        days = [dhaka_day(self.now(), offset) for offset in range(DAYS_AHEAD)]
        candidates = [day for day in days if day not in self.empty_days]
        while candidates:
            date = rng.choice(candidates)
            for movie in rng.sample(movies, len(movies)):
                self._pause(rng)
                shows = bookable_shows(self.api.list_movie_shows(movie["id"], date), self.now())
                if shows:
                    show = pick_show(rng, shows)
                    record |= {"date": date, "show_id": show["id"]}
                    return show
            self.empty_days.add(date)
            candidates.remove(date)
            logger.info("no bookable shows on this day", extra={"fields": {"date": date}})
        raise NoShows

    def _book(self, rng: random.Random, user: User, intent: str, record: dict[str, Any]) -> str:
        show = self._choose_show(rng, record)

        # Pick seats and hold them; on SEAT_TAKEN look at the map again (3 retries).
        hold_id = ""
        for retry in range(MAX_SEAT_TAKEN_RETRIES + 1):
            self._pause(rng)
            seats = pick_seats(rng, self.api.seat_map(show["id"]))
            if not seats:
                return SOLD_OUT
            record |= {"seats": seats, "seat_count": len(seats), "retries": retry}
            self._pause(rng)
            try:
                hold_id = self.api.create_hold(user.token, show["id"], seats)["holdId"]
                break
            except ApiError as e:
                if e.code != "SEAT_TAKEN":
                    raise
                logger.info(
                    "seats taken, picking again", extra={"fields": {"attempt": record["attempt"]}}
                )
        else:
            return SEAT_TAKEN
        self.open_hold = (user, hold_id)

        self._pause(rng)
        if intent == ABANDON:
            self.api.release_hold(user.token, hold_id)
            self.open_hold = None
            return ABANDONED

        card = DECLINE_CARD if intent == DECLINE else APPROVE_CARD
        record["card_last4"] = card[-4:]  # never the full number
        try:
            booking = self.api.create_booking(user.token, hold_id, card)
        except ApiError as e:
            if e.code == "PAYMENT_DECLINED":
                self.open_hold = None  # booking-svc released the hold
                return DECLINED
            if e.code == "HOLD_EXPIRED":
                self.open_hold = None
                return HOLD_EXPIRED
            if e.code == "SEAT_TAKEN":
                return SEAT_TAKEN  # the hold may still exist: released in _attempt
            raise
        self.open_hold = None
        record["booking_id"] = booking["id"]
        return CONFIRMED

    def _release_open_hold(self) -> None:
        """Give back seats this run still holds (stop requested, or a call failed).
        Best effort: a 404 just means booking-svc already released it."""
        if self.open_hold is None:
            return
        user, hold_id = self.open_hold
        self.open_hold = None
        try:
            self.api.release_hold(user.token, hold_id)
            logger.info("hold released", extra={"fields": {"hold_id": hold_id}})
        except ApiError as e:
            fields = {"hold_id": hold_id, "code": e.code} | _ids(e)
            logger.info("hold not released", extra={"fields": fields})


def _ids(e: ApiError) -> dict[str, str]:
    return {"request_id": e.request_id}

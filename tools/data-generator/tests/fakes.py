"""An in-memory cinema behind the Api interface, for unit tests (no HTTP)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from data_generator.api import ApiError
from data_generator.picker import DHAKA

# 10:00 in Dhaka on 3 Dec 2026.
NOW = datetime(2026, 12, 3, 4, 0, tzinfo=UTC)


def show_id(movie: str, date: str, hour: int) -> str:
    return f"sh-{date}-{movie}-{hour:02d}00"


class FakeApi:
    def __init__(
        self,
        now: datetime = NOW,
        movies: tuple[str, ...] = ("mv-001", "mv-002", "mv-003"),
        hours: tuple[int, ...] = (10, 12, 14, 17, 19, 21),
        day_offsets: tuple[int, ...] = tuple(range(7)),
        rows: int = 8,
        seats_per_row: int = 10,
    ) -> None:
        self.calls: list[str] = []
        self.passwords: dict[str, str] = {}
        self.token_lifetime = timedelta(minutes=60)
        self.now = now
        self.movies = movies
        self.layout = {"rows": rows, "seatsPerRow": seats_per_row}
        self.shows: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self.states: dict[str, dict[str, str]] = {}
        self.holds: dict[str, tuple[str, list[str]]] = {}
        self.bookings = 0
        self.seat_taken_holds = 0  # answer this many create_hold calls with SEAT_TAKEN
        self.failures: dict[str, ApiError] = {}  # method name → error raised every time
        self.hooks: dict[str, Callable[[], None]] = {}  # method name → run after the call
        self.last_map: dict[str, dict[str, str]] = {}  # show → states the client last saw
        self.hold_requests: list[tuple[list[str], dict[str, str]]] = []

        dhaka_today = now.astimezone(DHAKA).date()
        for offset in day_offsets:
            day = dhaka_today + timedelta(days=offset)
            date = day.isoformat()
            for movie in movies:
                for hour in hours:
                    sid = show_id(movie, date, hour)
                    starts = datetime(day.year, day.month, day.day, hour, tzinfo=DHAKA)
                    show = {
                        "id": sid,
                        "movieId": movie,
                        "startsAt": starts.astimezone(UTC).isoformat().replace("+00:00", "Z"),
                    }
                    self.shows.setdefault((movie, date), []).append(show)
                    self.states[sid] = {
                        f"{chr(65 + r)}{n}": "AVAILABLE"
                        for r in range(rows)
                        for n in range(1, seats_per_row + 1)
                    }

    def _call(self, name: str) -> None:
        self.calls.append(name)
        if name in self.failures:
            raise self.failures[name]

    def _after(self, name: str) -> None:
        if name in self.hooks:
            self.hooks[name]()

    def register(self, email: str, password: str, name: str) -> dict[str, Any]:
        self._call("register")
        self.passwords[email] = password
        return {"id": f"u-{len(self.passwords)}", "email": email}

    def login(self, email: str, password: str) -> dict[str, Any]:
        self._call("login")
        if self.passwords.get(email) != password:
            raise ApiError(401, "INVALID_CREDENTIALS", "", "rid")
        expires = (self.now + self.token_lifetime).isoformat()
        return {"token": f"tok-{email}", "expiresAt": expires}

    def list_movies(self) -> list[dict[str, Any]]:
        self._call("list_movies")
        return [{"id": m, "title": m} for m in self.movies]

    def list_movie_shows(self, movie_id: str, date: str) -> list[dict[str, Any]]:
        self._call("list_movie_shows")
        return list(self.shows.get((movie_id, date), []))

    def seat_map(self, show_id: str) -> dict[str, Any]:
        self._call("seat_map")
        states = self.states[show_id]
        self.last_map[show_id] = dict(states)
        seats = [{"id": seat, "state": state} for seat, state in states.items()]
        result = {"showId": show_id, "layout": self.layout, "seats": seats}
        self._after("seat_map")
        return result

    def create_hold(self, token: str, show_id: str, seats: list[str]) -> dict[str, Any]:
        self._call("create_hold")
        self.hold_requests.append((list(seats), self.last_map[show_id]))
        if self.seat_taken_holds > 0:
            self.seat_taken_holds -= 1
            raise ApiError(409, "SEAT_TAKEN", "seat taken", "rid")
        states = self.states[show_id]
        if any(states[s] != "AVAILABLE" for s in seats):
            raise ApiError(409, "SEAT_TAKEN", "seat taken", "rid")
        for s in seats:
            states[s] = "HELD"
        hold_id = f"hold-{len(self.hold_requests)}"
        self.holds[hold_id] = (show_id, seats)
        self._after("create_hold")
        return {"holdId": hold_id, "expiresAt": "2026-12-03T04:05:00Z"}

    def _free(self, hold_id: str) -> None:
        show, seats = self.holds.pop(hold_id)
        for s in seats:
            self.states[show][s] = "AVAILABLE"

    def release_hold(self, token: str, hold_id: str) -> None:
        self._call("release_hold")
        if hold_id not in self.holds:
            raise ApiError(404, "NOT_FOUND", "", "rid")
        self._free(hold_id)

    def create_booking(self, token: str, hold_id: str, card_number: str) -> dict[str, Any]:
        self._call("create_booking")
        if hold_id not in self.holds:
            raise ApiError(409, "HOLD_EXPIRED", "", "rid")
        if card_number == "4000000000000002":
            self._free(hold_id)  # booking-svc releases the hold on a decline
            raise ApiError(402, "PAYMENT_DECLINED", "", "rid")
        show, seats = self.holds.pop(hold_id)
        for s in seats:
            self.states[show][s] = "BOOKED"
        self.bookings += 1
        return {"id": f"bk-{self.bookings}", "status": "CONFIRMED"}

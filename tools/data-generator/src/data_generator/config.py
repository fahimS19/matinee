"""Configuration from environment variables only (ARCHITECTURE.md §2.2)."""

from collections.abc import Mapping
from dataclasses import dataclass


class ConfigError(ValueError):
    """A variable is missing or has a value the generator cannot use."""


@dataclass(frozen=True)
class Config:
    base_url: str
    bookings: int = 20
    new_users: int = 3
    seed: str | None = None
    delay_min_ms: int = 200
    delay_max_ms: int = 1500
    decline_rate: float = 0.05
    abandon_rate: float = 0.10
    log_level: str = "info"


def _int(env: Mapping[str, str], name: str, default: int, minimum: int) -> int:
    raw = env.get(name, "").strip()
    if raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number, got {raw!r}") from None
    if value < minimum:
        raise ConfigError(f"{name} must be at least {minimum}, got {value}")
    return value


def _rate(env: Mapping[str, str], name: str, default: float) -> float:
    raw = env.get(name, "").strip()
    if raw == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number between 0 and 1, got {raw!r}") from None
    if not 0 <= value <= 1:
        raise ConfigError(f"{name} must be between 0 and 1, got {value}")
    return value


def from_env(env: Mapping[str, str]) -> Config:
    base_url = env.get("BASE_URL", "").strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        raise ConfigError("BASE_URL is required, e.g. http://localhost:5173")

    delay_min = _int(env, "DELAY_MIN_MS", 200, 0)
    delay_max = _int(env, "DELAY_MAX_MS", 1500, 0)
    if delay_min > delay_max:
        raise ConfigError("DELAY_MIN_MS must not be larger than DELAY_MAX_MS")

    decline = _rate(env, "DECLINE_RATE", 0.05)
    abandon = _rate(env, "ABANDON_RATE", 0.10)
    if decline + abandon > 1:
        raise ConfigError("DECLINE_RATE + ABANDON_RATE must not be more than 1")

    seed = env.get("SEED", "").strip() or None
    return Config(
        base_url=base_url,
        bookings=_int(env, "BOOKINGS", 20, 0),
        # At least one user: bookings need someone logged in.
        new_users=_int(env, "NEW_USERS", 3, 1),
        seed=seed,
        delay_min_ms=delay_min,
        delay_max_ms=delay_max,
        decline_rate=decline,
        abandon_rate=abandon,
        log_level=env.get("LOG_LEVEL", "info"),
    )

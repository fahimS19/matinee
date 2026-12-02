import pytest

from data_generator.config import ConfigError, from_env


def test_defaults():
    c = from_env({"BASE_URL": "http://localhost:5173/"})
    assert c.base_url == "http://localhost:5173"
    assert (c.bookings, c.new_users, c.seed) == (20, 3, None)
    assert (c.delay_min_ms, c.delay_max_ms) == (200, 1500)
    assert (c.decline_rate, c.abandon_rate) == (0.05, 0.10)


def test_all_values():
    c = from_env(
        {
            "BASE_URL": "https://example.test",
            "BOOKINGS": "7",
            "NEW_USERS": "1",
            "SEED": "demo",
            "DELAY_MIN_MS": "0",
            "DELAY_MAX_MS": "0",
            "DECLINE_RATE": "0.5",
            "ABANDON_RATE": "0.5",
        }
    )
    assert (c.bookings, c.new_users, c.seed, c.decline_rate, c.abandon_rate) == (
        7,
        1,
        "demo",
        0.5,
        0.5,
    )


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"BASE_URL": "localhost:5173"},
        {"BASE_URL": "http://x", "BOOKINGS": "ten"},
        {"BASE_URL": "http://x", "BOOKINGS": "-1"},
        {"BASE_URL": "http://x", "NEW_USERS": "0"},
        {"BASE_URL": "http://x", "DECLINE_RATE": "1.5"},
        {"BASE_URL": "http://x", "DECLINE_RATE": "0.6", "ABANDON_RATE": "0.6"},
        {"BASE_URL": "http://x", "DELAY_MIN_MS": "500", "DELAY_MAX_MS": "100"},
    ],
)
def test_invalid(env):
    with pytest.raises(ConfigError):
        from_env(env)

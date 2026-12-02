"""Against the running local stack (see README), skipped unless TEST_BASE_URL is set."""

import os
import threading

import pytest

from data_generator.api import HttpApi
from data_generator.config import Config
from data_generator.generator import CONFIRMED, ERROR, Generator, exit_code

BASE_URL = os.environ.get("TEST_BASE_URL", "")

pytestmark = pytest.mark.skipif(not BASE_URL, reason="TEST_BASE_URL not set")


def test_three_bookings_against_the_real_api():
    config = Config(
        base_url=BASE_URL.rstrip("/"),
        bookings=3,
        new_users=1,
        delay_min_ms=0,
        delay_max_ms=100,
        decline_rate=0.0,
        abandon_rate=0.0,
    )
    summary = Generator(HttpApi(config.base_url), config, threading.Event()).run()

    assert summary.users_created == 1
    assert summary.attempts == 3
    assert summary.outcomes[CONFIRMED] >= 1
    assert summary.outcomes[ERROR] == 0
    assert exit_code(summary) == 0

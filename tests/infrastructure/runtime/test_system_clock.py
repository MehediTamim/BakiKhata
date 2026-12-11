"""The system clock is aware and in the shop's zone; the fixed clock is its fake.
A naive or foreign-zone time would shift the undo day boundary."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from bakikhata.infrastructure.runtime.system_clock import SystemClock
from tests.fakes.clock import FixedClock


def test_system_clock_is_aware_and_in_given_zone() -> None:
    zone = ZoneInfo("Asia/Dhaka")
    now = SystemClock(zone).now()
    assert now.tzinfo is zone
    assert now.utcoffset() == timedelta(hours=6)


def test_system_clock_keeps_utc() -> None:
    assert SystemClock(UTC).now().tzinfo is UTC


def test_fixed_clock_advances_and_rejects_naive() -> None:
    start = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
    clock = FixedClock(start)
    assert clock.now() == start
    clock.advance(90.5)
    assert clock.now() == start + timedelta(seconds=90.5)
    with pytest.raises(ValueError, match="aware"):
        FixedClock(datetime(2026, 12, 11, 10, 0))

from datetime import UTC, datetime

from bakikhata.domain.settings import BreakerSettings
from bakikhata.infrastructure.runtime.breaker import BreakerState, CircuitBreaker
from tests.fakes.clock import FixedClock


def _breaker() -> tuple[CircuitBreaker, FixedClock]:
    clock = FixedClock(datetime(2026, 12, 11, 9, 0, tzinfo=UTC))
    return CircuitBreaker(BreakerSettings(failures=3, cooldown_s=60.0), clock), clock


def _state(breaker: CircuitBreaker) -> BreakerState:
    return breaker.state


def _open(breaker: CircuitBreaker) -> None:
    for _ in range(3):
        breaker.failed()


def test_breaker_opens_after_three_failures_in_a_row() -> None:
    breaker, _ = _breaker()
    breaker.failed()
    breaker.failed()
    breaker.succeeded()
    breaker.failed()
    breaker.failed()
    assert _state(breaker) is BreakerState.CLOSED
    breaker.failed()
    assert _state(breaker) is BreakerState.OPEN
    assert breaker.allow() is False


def test_closed_breaker_allows() -> None:
    breaker, _ = _breaker()
    assert breaker.allow() is True


def test_open_breaker_refuses_until_cooldown() -> None:
    breaker, clock = _breaker()
    _open(breaker)
    clock.advance(59)
    assert breaker.allow() is False
    clock.advance(1)
    assert breaker.allow() is True
    assert _state(breaker) is BreakerState.HALF_OPEN
    assert breaker.allow() is False


def test_probe_success_closes_and_probe_failure_reopens() -> None:
    breaker, clock = _breaker()
    _open(breaker)
    clock.advance(60)
    assert breaker.allow() is True
    breaker.succeeded()
    assert _state(breaker) is BreakerState.CLOSED
    breaker.failed()
    breaker.failed()
    assert _state(breaker) is BreakerState.CLOSED  # count restarted at 0

    _open(breaker)
    clock.advance(60)
    assert breaker.allow() is True
    clock.advance(10)
    breaker.failed()
    assert _state(breaker) is BreakerState.OPEN
    clock.advance(59)
    assert breaker.allow() is False  # cooldown restarted at the probe's failure
    clock.advance(1)
    assert breaker.allow() is True

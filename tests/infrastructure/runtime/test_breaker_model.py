"""BreakerIntentModel: the circuit breaker around the LLM tier."""

from datetime import UTC, datetime

import pytest

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut, ModelUnavailable
from bakikhata.application.ports import Attempt
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.settings import BreakerSettings
from bakikhata.infrastructure.runtime.breaker import BreakerState, CircuitBreaker
from bakikhata.infrastructure.runtime.breaker_model import BreakerIntentModel
from bakikhata.infrastructure.runtime.health import HealthBoard, Readiness
from tests.fakes.clock import FixedClock
from tests.fakes.intent_model import FakeIntentModel, said


def _wrap(
    inner: FakeIntentModel,
) -> tuple[BreakerIntentModel, CircuitBreaker, FixedClock, list[BreakerState]]:
    clock = FixedClock(datetime(2026, 12, 11, 9, 0, tzinfo=UTC))
    breaker = CircuitBreaker(BreakerSettings(failures=3, cooldown_s=60.0), clock)
    seen: list[BreakerState] = []
    return BreakerIntentModel(inner, breaker, seen.append), breaker, clock, seen


def _read(model: BreakerIntentModel) -> None:
    model.read_intent("x", Attempt.FIRST)


def test_three_outages_open_the_breaker_and_skip_the_model() -> None:
    inner = FakeIntentModel(ModelUnavailable("a"), ModelTimedOut("b"), ModelUnavailable("c"))
    model, _, _, _ = _wrap(inner)
    for _ in range(3):
        with pytest.raises((ModelUnavailable, ModelTimedOut)):
            _read(model)
    with pytest.raises(ModelUnavailable, match="breaker open"):
        _read(model)
    assert len(inner.calls) == 3


def test_invalid_reply_does_not_count_as_an_outage() -> None:
    inner = FakeIntentModel(*[ModelReplyInvalid("bad")] * 5)
    model, breaker, _, seen = _wrap(inner)
    for _ in range(5):
        with pytest.raises(ModelReplyInvalid):
            _read(model)
    assert breaker.state is BreakerState.CLOSED
    assert seen == []


def test_probe_after_cooldown_closes_on_success() -> None:
    inner = FakeIntentModel(*[ModelUnavailable("x")] * 3, said(Intent.ADD_CREDIT))
    model, breaker, clock, seen = _wrap(inner)
    for _ in range(3):
        with pytest.raises(ModelUnavailable):
            _read(model)
    clock.advance(61)
    _read(model)
    assert breaker.state is BreakerState.CLOSED
    assert seen == [BreakerState.OPEN, BreakerState.CLOSED]


def test_an_unexpected_error_still_settles_the_probe() -> None:
    inner = FakeIntentModel(*[ModelUnavailable("x")] * 3, RuntimeError("boom"))
    model, breaker, clock, _ = _wrap(inner)
    for _ in range(3):
        with pytest.raises(ModelUnavailable):
            _read(model)
    clock.advance(61)
    with pytest.raises(RuntimeError):
        _read(model)
    assert breaker.state is not BreakerState.HALF_OPEN  # never left stuck refusing for good


def test_open_breaker_shows_on_the_health_board() -> None:
    board = HealthBoard(("llm",))
    board.mark_ready("llm")
    inner = FakeIntentModel(*[ModelUnavailable("x")] * 3)
    clock = FixedClock(datetime(2026, 12, 11, 9, 0, tzinfo=UTC))
    breaker = CircuitBreaker(BreakerSettings(failures=3, cooldown_s=60.0), clock)

    def show(state: BreakerState) -> None:
        if state is BreakerState.OPEN:
            board.mark_offline("llm", "breaker open")
        elif state is BreakerState.CLOSED:
            board.mark_ready("llm")

    model = BreakerIntentModel(inner, breaker, show)
    for _ in range(3):
        with pytest.raises(ModelUnavailable):
            _read(model)
    assert board.readiness("llm") is Readiness.OFFLINE

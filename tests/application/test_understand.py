"""understand(): one model call, one retry with a changed attempt, failures as values."""

import pytest

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut, ModelUnavailable
from bakikhata.application.ports import Attempt
from bakikhata.application.understand import ModelFailed, understand
from bakikhata.domain.conversation.intent import Intent
from tests.application.shop_fixtures import NOON, make_shop
from tests.fakes.clock import FixedClock
from tests.fakes.intent_model import FakeIntentModel, said


def test_understand_returns_the_proposal() -> None:
    model = FakeIntentModel(said(Intent.BALANCE, "করিম"))
    shop = make_shop(model)
    result = understand("t", "text", shop, shop.clock.now())
    assert result == said(Intent.BALANCE, "করিম")
    assert model.calls == [("t", Attempt.FIRST)]


def test_understand_retries_once_with_changed_attempt() -> None:
    model = FakeIntentModel(ModelReplyInvalid(), said(Intent.BALANCE))
    shop = make_shop(model)
    result = understand("t", "text", shop, shop.clock.now())
    assert result == said(Intent.BALANCE)
    assert model.calls == [("t", Attempt.FIRST), ("t", Attempt.RETRY)]


def test_understand_invalid_twice_fails_invalid() -> None:
    model = FakeIntentModel(ModelReplyInvalid(), ModelReplyInvalid())
    shop = make_shop(model)
    assert understand("t", "text", shop, shop.clock.now()) == ModelFailed("invalid")
    assert len(model.calls) == 2


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (ModelUnavailable(), ModelFailed("unavailable")),
        (ModelTimedOut(), ModelFailed("timeout")),
    ],
    ids=["unavailable", "timeout"],
)
def test_understand_unavailable_and_timeout_do_not_retry(
    error: Exception, expected: ModelFailed
) -> None:
    model = FakeIntentModel(error)
    shop = make_shop(model)
    assert understand("t", "text", shop, shop.clock.now()) == expected
    assert len(model.calls) == 1


def test_understand_skips_retry_past_wall_budget() -> None:
    clock = FixedClock(NOON)
    model = FakeIntentModel(ModelReplyInvalid(), clock=clock, takes_s=11)
    shop = make_shop(model, clock=clock)
    assert understand("t", "text", shop, NOON) == ModelFailed("wall")
    assert len(model.calls) == 1


def test_understand_voice_has_a_longer_wall_budget() -> None:
    clock = FixedClock(NOON)
    model = FakeIntentModel(ModelReplyInvalid(), said(Intent.BALANCE), clock=clock, takes_s=11)
    shop = make_shop(model, clock=clock)
    assert understand("t", "voice", shop, NOON) == said(Intent.BALANCE)
    assert len(model.calls) == 2

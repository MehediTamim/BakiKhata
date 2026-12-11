"""The IntentModel port, its errors and the scripted fake."""

from datetime import datetime, timedelta, timezone

import pytest

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut, ModelUnavailable
from bakikhata.application.ports import Attempt, IntentModel
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.khata.entry import Tier
from tests.fakes.clock import FixedClock
from tests.fakes.intent_model import FakeIntentModel, said

START = datetime(2026, 12, 11, 12, 0, tzinfo=timezone(timedelta(hours=6)))


def test_fake_model_replays_script_and_records_calls() -> None:
    first, second = said(Intent.BALANCE, "রহিম"), said(Intent.ADD_CREDIT, "করিম", "৫০০")
    model = FakeIntentModel(first, ModelReplyInvalid(), second)
    assert model.read_intent("x", Attempt.FIRST) is first
    with pytest.raises(ModelReplyInvalid):
        model.read_intent("x", Attempt.RETRY)
    assert model.read_intent("y", Attempt.RETRY) is second
    assert model.calls == [("x", Attempt.FIRST), ("x", Attempt.RETRY), ("y", Attempt.RETRY)]


def test_fake_model_with_empty_script_fails_loudly() -> None:
    with pytest.raises(AssertionError, match="unexpected model call"):
        FakeIntentModel().read_intent("x", Attempt.FIRST)


def test_fake_model_advances_clock_by_takes_s() -> None:
    clock = FixedClock(START)
    FakeIntentModel(said(Intent.OTHER), clock=clock, takes_s=9).read_intent("x", Attempt.FIRST)
    assert clock.now() == START + timedelta(seconds=9)


def test_said_is_an_llm_tier_proposal() -> None:
    proposal = said(Intent.ADD_PAYMENT, "রহিম", "২০০")
    assert (proposal.tier, proposal.customer_text, proposal.amount_text) == (
        Tier.LLM,
        "রহিম",
        "২০০",
    )


def test_fake_model_is_an_intent_model() -> None:
    model: IntentModel = FakeIntentModel()
    assert model is not None


@pytest.mark.parametrize("error", [ModelUnavailable, ModelTimedOut, ModelReplyInvalid])
def test_model_errors_are_exceptions(error: type[Exception]) -> None:
    assert issubclass(error, Exception)
    assert error.__doc__

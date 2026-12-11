"""Tests for the dialogue clock: the 120 s TTL is inclusive, and bad clocks are refused loudly.
A naive time, an answer before the question or a non-positive TTL raise; they never confirm."""

from datetime import datetime

import pytest

from bakikhata.domain.conversation.dialogue import (
    AwaitingField,
    AwaitingYesNo,
    Confirmed,
    DialogueClock,
    Expired,
    answer,
)
from bakikhata.domain.conversation.draft import AskField
from tests.domain.conversation.dialogue_builders import ASKED, DRAFT, PENDING, TTL_S, WAITING, at


def test_yes_after_ttl_expires() -> None:
    assert isinstance(answer(WAITING, "হ্যাঁ", at(TTL_S)), Confirmed)
    assert answer(WAITING, "হ্যাঁ", at(TTL_S + 1)) == Expired(DRAFT)


@pytest.mark.parametrize("text", ["না", "না, ৬০০", "কী?", "হ্যাঁ?"])
def test_any_reply_after_ttl_expires(text: str) -> None:
    assert answer(WAITING, text, at(TTL_S + 1)) == Expired(DRAFT)


def test_field_answer_after_ttl_expires() -> None:
    state = AwaitingField(PENDING, AskField.AMOUNT, ASKED, 1)
    assert answer(state, "৮০০", at(TTL_S + 1)) == Expired(PENDING)


def test_naive_now_is_refused() -> None:
    with pytest.raises(ValueError, match="now must be timezone-aware"):
        answer(WAITING, "হ্যাঁ", DialogueClock(datetime(2026, 12, 11, 12, 0), TTL_S))


def test_naive_asked_at_is_refused() -> None:
    naive = AwaitingYesNo(DRAFT, datetime(2026, 12, 11, 12, 0), 0)
    with pytest.raises(ValueError, match="asked_at must be timezone-aware"):
        answer(naive, "হ্যাঁ", at(30))


def test_answer_before_the_question_is_refused() -> None:
    with pytest.raises(ValueError, match="before"):
        answer(WAITING, "হ্যাঁ", at(-1))


@pytest.mark.parametrize(
    "ttl", [0, -1, float("nan"), 120.0, True], ids=["zero", "negative", "nan", "float", "bool"]
)
def test_clock_needs_a_positive_whole_ttl(ttl: object) -> None:
    with pytest.raises(ValueError, match="draft_ttl_s"):
        DialogueClock(ASKED, ttl)  # type: ignore[arg-type]

"""The intent vocabulary, the guard results and the Behaviour names."""

import pytest
from eval.schema import INTENTS

from bakikhata.domain.conversation import replies
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import (
    AskFor,
    Confirm,
    Decline,
    OverCap,
    Pass,
    Refuse,
)
from bakikhata.domain.conversation.intent import (
    ENTRY_INTENTS,
    READ_INTENTS,
    REVERSAL_INTENTS,
    Intent,
)
from bakikhata.domain.khata.policy import Blocked
from bakikhata.domain.money import Taka


def test_intent_values_are_the_eval_intents_plus_unclear() -> None:
    assert {i.value for i in Intent} - {"unclear"} == INTENTS


def test_intent_sets_are_disjoint_and_cover_actions() -> None:
    assert not ENTRY_INTENTS & REVERSAL_INTENTS
    assert not ENTRY_INTENTS & READ_INTENTS
    assert not REVERSAL_INTENTS & READ_INTENTS
    assert {Intent.ADD_CREDIT, Intent.ADD_PAYMENT} == ENTRY_INTENTS
    assert {Intent.UNDO_LAST, Intent.CORRECT_LAST} == REVERSAL_INTENTS
    assert Intent.UNCLEAR not in ENTRY_INTENTS | REVERSAL_INTENTS | READ_INTENTS


def test_confirm_accepts_only_confirmation_fields() -> None:
    assert Confirm(AskField.CONFIRM_DATE).field is AskField.CONFIRM_DATE
    with pytest.raises(ValueError):
        Confirm(AskField.AMOUNT)


def test_guard_results_are_values() -> None:
    assert Pass() == Pass()
    assert Decline() == Decline()
    assert AskFor(AskField.AMOUNT).choices == ()
    assert Refuse(Blocked()) == Refuse(Blocked())
    assert OverCap(Taka(5), Taka(3)).cap == Taka(3)


def test_ask_intent_reply_is_bangla() -> None:
    assert replies.ask(AskField.INTENT) == "কী করতে চান? বাকি, জমা, না হিসাব? পুরো কথাটা আবার বলুন"

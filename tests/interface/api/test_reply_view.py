"""The reply view: tap choices that the dialogue accepts, and Turn to ReplyOut."""

from datetime import datetime, timedelta, timezone

import pytest

from bakikhata.application.session import Reply, Session, Why
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import (
    AwaitingField,
    AwaitingYesNo,
    Confirmed,
    DialogueClock,
    DialogueState,
    FieldFilled,
    Idle,
    Rejected,
    answer,
)
from bakikhata.domain.conversation.draft import AskField, Draft, NewEntry
from bakikhata.domain.conversation.pending import Origin, PendingCustomer
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import EntryKind, Tier
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from bakikhata.interface.api.conversation import Turn, Unheard
from bakikhata.interface.api.reply_view import CATEGORIES, YES_NO, choices_for, reply_out

NOON = datetime(2026, 12, 11, 12, tzinfo=timezone(timedelta(hours=6)))
CLOCK = DialogueClock(NOON, 120)
ORIGIN = Origin("x", "text", NOON, None, None)
PENDING = PendingCustomer("সুমন", None, ORIGIN)


def _yes_no() -> AwaitingYesNo:
    entry = NewEntry(CustomerId("c01"), EntryKind.CREDIT, Taka(500))
    return AwaitingYesNo(Draft("d1", entry, "x", "text", NOON), NOON, 0)


def _field(field: AskField) -> AwaitingField:
    return AwaitingField(PENDING, field, NOON, 0)


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        (Idle(), ()),
        (_yes_no(), YES_NO),
        (_field(AskField.CATEGORY), CATEGORIES),
        (_field(AskField.NEW_CUSTOMER), YES_NO),
        (_field(AskField.CONFIRM_NAME), YES_NO),
        (_field(AskField.AMOUNT), ()),
    ],
)
def test_choices_follow_the_dialogue_state(state: DialogueState, expected: tuple[str, ...]) -> None:
    assert choices_for(state) == expected


def test_choice_words_are_answers_the_dialogue_accepts() -> None:
    yes, no = YES_NO
    assert isinstance(answer(_yes_no(), yes, CLOCK), Confirmed)
    assert isinstance(answer(_yes_no(), no, CLOCK), Rejected)
    new, regular = CATEGORIES
    for word, category in ((new, Category.NEW), (regular, Category.REGULAR)):
        filled = answer(_field(AskField.CATEGORY), word, CLOCK)
        assert isinstance(filled, FieldFilled)
        assert isinstance(filled.pending, PendingCustomer)
        assert filled.pending.category is category
    assert CATEGORIES[0] == "নতুন"


def test_reply_out_maps_why_and_notice() -> None:
    why = Why(Tier.RULES, ("amount_guard",), "said", "llm_timeout")
    reply = Reply(Behaviour.ASK, "কত টাকা?", Session(_field(AskField.AMOUNT)), why=why, notice="n")
    out = reply_out(Turn(reply, "b-3", 42, heard="শুনলাম"))
    assert (out.behaviour, out.text, out.turn, out.heard, out.notice) == (
        "ask",
        "কত টাকা?",
        "b-3",
        "শুনলাম",
        "n",
    )
    assert out.choices == []
    assert out.why.model_dump() == {
        "tier": "rules",
        "guards": ["amount_guard"],
        "customer_source": "said",
        "model_failure": "llm_timeout",
        "elapsed_ms": 42,
    }


def test_choices_come_from_the_new_session() -> None:
    reply = Reply(Behaviour.ASK, "ঠিক?", Session(_yes_no()))
    assert reply_out(Turn(reply, "b-1", 1)).choices == list(YES_NO)


def test_unheard_is_an_ask_with_no_choices() -> None:
    out = reply_out(Unheard("আবার বলুন", "b-0"))
    assert (out.behaviour, out.text, out.turn, out.choices, out.heard) == (
        "ask",
        "আবার বলুন",
        "b-0",
        [],
        None,
    )
    assert (out.why.tier, out.why.guards, out.why.elapsed_ms) == (None, [], 0)


def test_voice_read_back_shows_what_was_heard_in_the_text() -> None:
    reply = Reply(Behaviour.DO, "করিম ৫০০ টাকা। হ্যাঁ?", Session(_yes_no()))
    out = reply_out(Turn(reply, "b-1", 5, heard="করিম পাঁচশ"))
    assert out.text == "আপনি কি বললেন: “করিম পাঁচশ”? করিম ৫০০ টাকা। হ্যাঁ?"


def test_a_prefix_already_in_the_text_is_not_added_twice() -> None:
    text = "আপনি কি বললেন: “করিম পাঁচশ”? করিম ৫০০ টাকা। হ্যাঁ?"
    out = reply_out(Turn(Reply(Behaviour.DO, text, Session(_yes_no())), "b-1", 5, heard="করিম পাঁচশ"))
    assert out.text == text


def test_voice_reply_that_is_not_a_read_back_keeps_its_text() -> None:
    reply = Reply(Behaviour.ASK, "কত টাকা?", Session(_field(AskField.AMOUNT)))
    assert reply_out(Turn(reply, "b-1", 5, heard="করিম")).text == "কত টাকা?"

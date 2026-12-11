"""Tests for the yes/no read-back: only an exact, non-questioning yes mints a ConfirmedDraft.
No, "না, <amount>", a questioning yes and every other reply are values, never a write."""

from datetime import timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from bakikhata.domain.conversation.dialogue import (
    AmountChanged,
    AskAgain,
    AwaitingYesNo,
    Confirmed,
    Idle,
    NotAnAnswer,
    Rejected,
    answer,
)
from bakikhata.domain.conversation.dialogue_words import NO_WORDS, YES_WORDS, is_reply_word
from bakikhata.domain.conversation.draft import ConfirmedDraft
from bakikhata.domain.language.normalize import normalize
from tests.domain.conversation.dialogue_builders import (
    ASKED,
    DRAFT,
    UNDO,
    WAITING,
    at,
    with_amount,
)


def test_word_lists_are_decision_44_in_normalized_form() -> None:
    yes = {"হ্যাঁ", "হ্যা", "হা", "জি", "জ্বি", "ঠিক আছে", "yes", "ji", "ok", "okay"}
    assert {normalize(w) for w in (*yes, "thik ache", "hae")} == YES_WORDS
    assert {normalize(w) for w in ("না", "no", "na", "nah")} == NO_WORDS
    assert all(normalize(word) == word for word in YES_WORDS | NO_WORDS)


@pytest.mark.parametrize("text", [*sorted(YES_WORDS), "হ্যাঁ।", "Yes!", "  ok ", "OK.", "জি!!"])
def test_yes_confirms_and_carries_confirmed_at(text: str) -> None:
    result = answer(WAITING, text, at(30))
    assert result == Confirmed(ConfirmedDraft(DRAFT, ASKED + timedelta(seconds=30)))


@pytest.mark.parametrize("text", ["জি?", "ok?", "হ্যাঁ?", "yes ?", "হ্যাঁ!?", "ঠিক আছে?", "হ্যাঁ ???"])
def test_questioning_yes_asks_again(text: str) -> None:
    assert answer(WAITING, text, at(30)) == AskAgain(DRAFT)


@given(
    head=st.one_of(st.sampled_from(sorted(YES_WORDS)), st.text(max_size=8)),
    tail=st.text(max_size=8),
)
def test_text_with_a_question_mark_never_confirms(head: str, tail: str) -> None:
    result = answer(WAITING, f"{head}?{tail}", at(30))
    assert not isinstance(result, Confirmed)


@given(reply=st.text())
def test_confirmed_implies_the_reply_is_a_plain_yes_word(reply: str) -> None:
    if isinstance(answer(WAITING, reply, at(30)), Confirmed):
        assert normalize(reply).strip() in YES_WORDS
        assert "?" not in reply


@pytest.mark.parametrize("text", [*sorted(NO_WORDS), "না।", "No.", " nah! ", "no?"])
def test_no_rejects_without_confirming(text: str) -> None:
    assert answer(WAITING, text, at(30)) == Rejected()


@pytest.mark.parametrize("text", ["না, ৬০০", "না ছয়শো টাকা", "no, 600 taka", "na 600।"])
def test_no_with_amount_changes_amount_once(text: str) -> None:
    result = answer(WAITING, text, at(30))
    assert result == AmountChanged(with_amount(DRAFT, 600))


def test_second_amount_change_is_not_an_answer() -> None:
    used = AwaitingYesNo(DRAFT, ASKED, 1)
    assert answer(used, "না, ৬০০", at(30)) == NotAnAnswer(DRAFT)


@pytest.mark.parametrize(
    "text",
    ["না, ৫০০", "না, পাঁচশো নয়", "না, ৫০০ না ৬০০", "না, ৬০০ এর মতো", "না, পুরো", "না,", "না না"],
    ids=["same", "negation", "several", "approximate", "whole", "nothing", "no-no"],
)
def test_no_with_anything_but_one_new_amount_is_not_an_answer(text: str) -> None:
    assert answer(WAITING, text, at(30)) == NotAnAnswer(DRAFT)


def test_amount_change_on_a_draft_without_an_amount_is_not_an_answer() -> None:
    assert answer(AwaitingYesNo(UNDO, ASKED, 0), "না, ৬০০", at(30)) == NotAnAnswer(UNDO)


@pytest.mark.parametrize(
    "text", ["হ্যাঁ, তবে ৬০০", "yes please", "ok ok", "হ্যাঁ না", "", "   ", "।", "৫০০"]
)
def test_yes_with_extra_words_is_not_an_answer(text: str) -> None:
    assert answer(WAITING, text, at(30)) == NotAnAnswer(DRAFT)


@given(
    yes=st.sampled_from(sorted(YES_WORDS)),
    tail=st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789কখগনাহ্যাঁ", min_size=1),
)
def test_yes_followed_by_any_word_never_confirms(yes: str, tail: str) -> None:
    result = answer(WAITING, f"{yes}, {tail}", at(30))
    assert not isinstance(result, Confirmed)


def test_idle_carries_no_draft() -> None:
    assert Idle() == Idle()


@pytest.mark.parametrize(
    ("text", "expected"),
    [("হ্যাঁ।", True), ("no", True), ("হ্যাঁ, তবে", False), ("৫০০", False)],
)
def test_is_reply_word(text: str, expected: bool) -> None:
    assert is_reply_word(text) is expected

"""Tests for answers to one asked field: amount, customer, direction, name, category.
Anything else, including "করিম না", cancels as NotAnAnswer; nothing here confirms a write."""

from dataclasses import replace

import pytest

from bakikhata.domain.conversation.dialogue import (
    Agreed,
    AskAgain,
    AwaitingField,
    FieldFilled,
    NotAnAnswer,
    Rejected,
    answer,
)
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.pending import PendingEntry
from bakikhata.domain.customers.customer import Customer
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from tests.domain.conversation.dialogue_builders import (
    ASKED,
    BORO,
    CHOTO,
    KARIM,
    NEW_PERSON,
    NO_CUSTOMER,
    NO_DIRECTION,
    PENDING,
    at,
)


def _ask(field: AskField, pending: object = PENDING, choices: object = None) -> AwaitingField:
    return AwaitingField(pending, field, ASKED, 1, choices)  # type: ignore[arg-type]


@pytest.mark.parametrize("field", [AskField.AMOUNT, AskField.TOTAL])
@pytest.mark.parametrize("text", ["৮০০", "আটশো টাকা", "800 tk।"])
def test_field_answer_fills_amount(field: AskField, text: str) -> None:
    assert answer(_ask(field), text, at(30)) == FieldFilled(
        replace(PENDING, amount=Taka(800), answered=frozenset({field}))
    )


@pytest.mark.parametrize("text", ["", "৫০০ ৬০০", "৫০০ এর মতো", "পুরো", "হ্যাঁ", "০", "পাঁচশো নয়"])
def test_field_amount_accepts_only_one_amount(text: str) -> None:
    assert answer(_ask(AskField.AMOUNT), text, at(30)) == NotAnAnswer(PENDING)


@pytest.mark.parametrize(
    ("field", "choices", "text", "picked"),
    [
        (AskField.WHICH_CUSTOMER, (BORO, CHOTO), "ছোট রহিম", CHOTO),
        (AskField.WHICH_CUSTOMER, (BORO, CHOTO), "বড় রহিমকে", BORO),
        (AskField.CUSTOMER, (KARIM, BORO, CHOTO), "করিমের", KARIM),
        (AskField.CUSTOMER, (KARIM, BORO, CHOTO), "করিম ভাই।", KARIM),
    ],
)
def test_field_answer_picks_customer(
    field: AskField, choices: tuple[Customer, ...], text: str, picked: Customer
) -> None:
    state = _ask(field, NO_CUSTOMER, CustomerBook(choices))
    assert answer(state, text, at(30)) == FieldFilled(
        replace(NO_CUSTOMER, customer=picked.id, answered=frozenset({field}))
    )


@pytest.mark.parametrize(
    ("choices", "text"),
    [((BORO, CHOTO), "রহিম"), ((BORO, CHOTO), "জামাল"), ((BORO, CHOTO), "হ্যাঁ"), (None, "করিম")],
    ids=["ambiguous", "not-found", "yes", "no-choices"],
)
def test_field_customer_needs_exactly_one_found(
    choices: tuple[Customer, ...] | None, text: str
) -> None:
    book = None if choices is None else CustomerBook(choices)
    state = _ask(AskField.WHICH_CUSTOMER, NO_CUSTOMER, book)
    assert answer(state, text, at(30)) == NotAnAnswer(NO_CUSTOMER)


@pytest.mark.parametrize("field", [AskField.CUSTOMER, AskField.WHICH_CUSTOMER])
@pytest.mark.parametrize("text", ["করিম না", "না, করিম", "রহিম না, করিম", "করিম no"])
def test_customer_answer_with_a_no_word_is_not_an_answer(field: AskField, text: str) -> None:
    state = _ask(field, NO_CUSTOMER, CustomerBook((KARIM, BORO)))
    assert answer(state, text, at(30)) == NotAnAnswer(NO_CUSTOMER)


@pytest.mark.parametrize(
    ("text", "kind"),
    [("বাকি", EntryKind.CREDIT), ("জমা দিল", EntryKind.PAYMENT), ("দিল না", None), ("হ্যাঁ", None)],
)
def test_direction_answer_sets_kind(text: str, kind: EntryKind | None) -> None:
    result = answer(_ask(AskField.DIRECTION, NO_DIRECTION), text, at(30))
    expected = (
        NotAnAnswer(NO_DIRECTION)
        if kind is None
        else FieldFilled(replace(NO_DIRECTION, kind=kind, answered=frozenset({AskField.DIRECTION})))
    )
    assert result == expected


def test_confirm_name_yes_picks_the_one_choice() -> None:
    state = _ask(AskField.CONFIRM_NAME, NO_CUSTOMER, CustomerBook((KARIM,)))
    assert answer(state, "হ্যাঁ", at(30)) == FieldFilled(
        replace(NO_CUSTOMER, customer=KARIM.id, answered=frozenset({AskField.CONFIRM_NAME}))
    )


def test_confirm_name_yes_with_two_choices_is_not_an_answer() -> None:
    state = _ask(AskField.CONFIRM_NAME, NO_CUSTOMER, CustomerBook((BORO, CHOTO)))
    assert answer(state, "হ্যাঁ", at(30)) == NotAnAnswer(NO_CUSTOMER)


def test_confirm_name_naming_a_choice_picks_it() -> None:
    state = _ask(AskField.CONFIRM_NAME, NO_CUSTOMER, CustomerBook((BORO, CHOTO)))
    assert answer(state, "ছোট রহিম", at(30)) == FieldFilled(
        replace(NO_CUSTOMER, customer=CHOTO.id, answered=frozenset({AskField.CONFIRM_NAME}))
    )


def test_confirm_name_question_asks_again() -> None:
    state = _ask(AskField.CONFIRM_NAME, NO_CUSTOMER, CustomerBook((KARIM,)))
    assert answer(state, "জি?", at(30)) == AskAgain(NO_CUSTOMER)


def test_confirm_name_no_is_rejected() -> None:
    state = _ask(AskField.CONFIRM_NAME, NO_CUSTOMER, CustomerBook((KARIM,)))
    assert answer(state, "না", at(30)) == Rejected()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("হ্যাঁ", Agreed()),
        ("জি?", AskAgain(NEW_PERSON)),
        ("না", Rejected()),
        ("জামাল", NotAnAnswer(NEW_PERSON)),
    ],
)
def test_new_customer_answers(text: str, expected: object) -> None:
    assert answer(_ask(AskField.NEW_CUSTOMER, NEW_PERSON), text, at(30)) == expected


def test_full_name_keeps_the_words_as_said() -> None:
    result = answer(_ask(AskField.FULL_NAME, NEW_PERSON), "Selim Reza।", at(30))
    assert result == FieldFilled(replace(NEW_PERSON, name_text="Selim Reza"))


@pytest.mark.parametrize("text", ["", "না", "হ্যাঁ"])
def test_full_name_is_not_a_yes_or_no_or_empty(text: str) -> None:
    assert answer(_ask(AskField.FULL_NAME, NEW_PERSON), text, at(30)) == NotAnAnswer(NEW_PERSON)


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("নিয়মিত", Category.REGULAR),
        ("নতুন", Category.NEW),
        ("নতুন ক্যাটাগরি।", Category.NEW),
        ("ব্লক", None),
        ("জানি না", None),
    ],
)
def test_category_answer(text: str, category: Category | None) -> None:
    expected = (
        NotAnAnswer(NEW_PERSON)
        if category is None
        else FieldFilled(replace(NEW_PERSON, category=category))
    )
    assert answer(_ask(AskField.CATEGORY, NEW_PERSON), text, at(30)) == expected


@pytest.mark.parametrize("field", [AskField.INTENT, AskField.ONE_ENTRY, AskField.CONFIRM_DATE])
def test_unanswerable_fields_cancel(field: AskField) -> None:
    assert answer(_ask(field), "হ্যাঁ", at(30)) == NotAnAnswer(PENDING)


@pytest.mark.parametrize("field", [AskField.AMOUNT, AskField.CUSTOMER, AskField.DIRECTION])
def test_entry_fields_on_a_pending_customer_cancel(field: AskField) -> None:
    state = _ask(field, NEW_PERSON, CustomerBook((KARIM,)))
    assert answer(state, "করিম ৮০০ বাকি", at(30)) == NotAnAnswer(NEW_PERSON)


@pytest.mark.parametrize("field", [AskField.FULL_NAME, AskField.CATEGORY, AskField.CONFIRM_NAME])
def test_customer_fields_on_a_pending_entry_cancel(field: AskField) -> None:
    assert answer(_ask(field), "Selim নতুন", at(30)) == NotAnAnswer(PENDING)


def test_a_filled_field_is_remembered_as_answered() -> None:
    outcome = answer(_ask(AskField.TOTAL), "৩০০", at(0))
    assert isinstance(outcome, FieldFilled) and isinstance(outcome.pending, PendingEntry)
    assert outcome.pending.answered == frozenset({AskField.TOTAL})

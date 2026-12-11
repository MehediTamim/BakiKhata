"""Runs 2 to 4 and the direction policies, over one model reply and one shop."""

from datetime import datetime, timedelta, timezone

import pytest

from bakikhata.application.session import Label
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.customer_pick import PickContext
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.conversation.reading import read
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.language.follow_up import LastCustomer
from bakikhata.domain.money import Taka
from bakikhata.interface.ablation.ablated import direction_policies, run2, run3, run4
from bakikhata.interface.ablation.baseline import Prediction
from tests.fakes.intent_model import said

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone(timedelta(hours=6)))
C01 = CustomerId("c01")
C04 = CustomerId("c04")


def _context(book: CustomerBook, last: LastCustomer | None = None) -> PickContext:
    return PickContext(book, last, NOW, 120)


def _ask(field: AskField, **rest: object) -> Prediction:
    return Prediction(Behaviour.ASK, Label(ask_for=field, **rest))  # type: ignore[arg-type]


def test_run2_reads_the_amount_from_the_text(book: CustomerBook) -> None:
    text = "করিম পাঁচশো টাকা বাকি নিল"
    proposal = said(Intent.ADD_CREDIT, "করিম", "")
    expected = Prediction(
        Behaviour.DO, Label(intent=Intent.ADD_CREDIT, customer=C01, amount=Taka(500))
    )
    assert run2(proposal, read(text, proposal.intent), book) == expected


def test_run3_asks_direction_on_disagreement(book: CustomerBook) -> None:
    text = "করিম ৫০০ টাকা বাকি নিল"
    proposal = said(Intent.ADD_PAYMENT, "করিম", "৫০০")
    assert run3(proposal, read(text, proposal.intent), book) == _ask(
        AskField.DIRECTION, customer=C01
    )


def test_run3_keeps_agreeing_entries_and_other_intents(book: CustomerBook) -> None:
    text = "করিম ৫০০ টাকা বাকি নিল"
    credit = said(Intent.ADD_CREDIT, "করিম", "")
    assert run3(credit, read(text, credit.intent), book) == Prediction(
        Behaviour.DO, Label(intent=Intent.ADD_CREDIT, customer=C01, amount=Taka(500))
    )
    other = said(Intent.OTHER)
    assert run3(other, read(text, other.intent), book).behaviour is Behaviour.DECLINE


def _run4(
    book: CustomerBook, text: str, proposal: IntentProposal, last: LastCustomer | None = None
) -> Prediction:
    return run4(proposal, read(text, proposal.intent), _context(book, last))


def test_run4_two_rahims_ask_which(book: CustomerBook) -> None:
    got = _run4(book, "রহিম ৫০০ টাকা বাকি নিল", said(Intent.ADD_CREDIT, "রহিম"))
    assert got == _ask(AskField.WHICH_CUSTOMER, intent=Intent.ADD_CREDIT, amount=Taka(500))


def test_run4_unknown_name_asks_new_customer(book: CustomerBook) -> None:
    got = _run4(book, "Mostofa er khata", said(Intent.ADD_CREDIT, "Mostofa"))
    assert got == _ask(AskField.NEW_CUSTOMER)


def test_run4_customer_is_asked_before_direction(book: CustomerBook) -> None:
    got = _run4(book, "রহিম ৫০০", said(Intent.ADD_CREDIT, "রহিম"))
    assert got == _ask(AskField.WHICH_CUSTOMER)


def test_run4_pronoun_uses_the_last_customer(book: CustomerBook) -> None:
    last = LastCustomer(C04, NOW - timedelta(seconds=30))
    got = _run4(book, "ওর ২০০ টাকা বাকি", said(Intent.ADD_CREDIT, ""), last)
    assert got == Prediction(
        Behaviour.DO, Label(intent=Intent.ADD_CREDIT, customer=C04, amount=Taka(200))
    )


def test_run4_named_customer_with_unclear_direction_asks_direction(book: CustomerBook) -> None:
    got = _run4(book, "করিম ৫০০ টাকা বাকি নিল", said(Intent.ADD_PAYMENT, "করিম", "৫০০"))
    assert got == _ask(AskField.DIRECTION, customer=C01)


def test_run4_balance_of_two_rahims_asks_which(book: CustomerBook) -> None:
    got = _run4(book, "রহিমের হিসাব কত", said(Intent.BALANCE, "রহিম"))
    assert got == _ask(AskField.WHICH_CUSTOMER, intent=Intent.BALANCE)


def test_run4_balance_of_a_stranger_asks_for_a_customer(book: CustomerBook) -> None:
    got = _run4(book, "Mostofa er hisab", said(Intent.BALANCE, "Mostofa"))
    assert got == _ask(AskField.CUSTOMER, intent=Intent.BALANCE)


@pytest.mark.parametrize(
    ("text", "proposal", "expected"),
    [
        (
            "করিমের শেষটা ভুল, ৬০০ হবে",
            said(Intent.CORRECT_LAST, "করিম"),
            Prediction(
                Behaviour.DO, Label(intent=Intent.CORRECT_LAST, customer=C01, amount=Taka(600))
            ),
        ),
        (
            "রহিমের শেষটা ফেরত নাও",
            said(Intent.UNDO_LAST, "রহিম"),
            _ask(AskField.WHICH_CUSTOMER, intent=Intent.UNDO_LAST),
        ),
        (
            "শেষটা ফেরত নাও",
            said(Intent.UNDO_LAST),
            Prediction(Behaviour.DO, Label(intent=Intent.UNDO_LAST)),
        ),
    ],
)
def test_run4_reversals_scan_the_sentence(
    book: CustomerBook, text: str, proposal: IntentProposal, expected: Prediction
) -> None:
    assert _run4(book, text, proposal) == expected


def test_run4_other_intents_follow_run3(book: CustomerBook) -> None:
    got = _run4(book, "আজকের হিসাব", said(Intent.DAILY_SUMMARY))
    assert got == Prediction(Behaviour.DO, Label(intent=Intent.DAILY_SUMMARY))


def test_direction_policies() -> None:
    got = direction_policies(Intent.ADD_CREDIT, "করিম ৫০০ টাকা দিল")
    assert got == {
        "llm_only": "credit",
        "lexicon_only": "payment",
        "agree_or_ask": None,
        "lexicon_else_llm": "payment",
    }
    assert set(direction_policies(Intent.BALANCE, "করিম ৫০০").values()) == {None}


def test_direction_policies_agree_and_model_missing() -> None:
    agree = direction_policies(Intent.ADD_CREDIT, "করিম ৫০০ টাকা বাকি নিল")
    assert agree["agree_or_ask"] == "credit"
    assert direction_policies(None, "করিম ৫০০ টাকা বাকি নিল")["lexicon_else_llm"] == "credit"

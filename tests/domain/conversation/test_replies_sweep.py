"""Sweeps over every public reply: Bangla only, no minus sign, bad names and amounts refused."""

import inspect
import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import pytest

from bakikhata.domain.conversation import replies, replies_changes, replies_reads
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.language.number_words import MAX_WORDS
from bakikhata.domain.money import Taka

LATIN = re.compile(r"[A-Za-z]")
MINUS_DIGIT = re.compile(r"-\s?[0-9০-৯]")


_KARIM = Customer(CustomerId("c01"), Name("করিম"), (), None, "01711111238", Category.REGULAR)
_AT = datetime(2026, 12, 11, 12, 5, tzinfo=timezone(timedelta(hours=6)))
_MODULES = (replies, replies_changes, replies_reads)


def _changes_and_reads_samples(amounts: list[Taka]) -> dict[str, list[tuple[object, ...]]]:
    n = "করিম"
    positive = [a for a in amounts if a.value > 0]
    shown = [
        replies_changes.Shown(n, k, p, _AT, b, a)
        for k in EntryKind
        for p in positive
        for b in amounts
        for a in amounts
    ]
    rows = tuple(replies_reads.DueRow(n, p, near) for p in positive for near in (True, False))
    zero_or_five = (Taka(0), Taka(5))
    return {
        "undo_read_back": [(s,) for s in shown],
        "correction_read_back": [(s, p) for s in shown[:12] for p in positive],
        "customer_read_back": [(n, c, p) for c in Category for p in positive],
        "written_undo": [(n, k, p) for k in EntryKind for p in positive],
        "written_correction": [(n, k, p, q) for k in EntryKind for p in positive for q in positive],
        "written_customer": [(n,)],
        "no_matching_entry": [(p,) for p in positive],
        "did_you_say": [("করিম পাঁচশো", "করিম ৫০০ টাকা। হ্যাঁ?")],
        "dues_list": [(rows,), ((),)],
        "day_summary": [(a, b, c) for a in zero_or_five for b in zero_or_five for c in (0, 3)],
        "reminder": [(n, p) for p in positive],
    }


def _samples() -> dict[str, list[tuple[object, ...]]]:
    amounts = [Taka(v) for v in (0, 9, 500, 1_100, -200, MAX_WORDS + 1)]
    n = "করিম"
    return {
        "taka_text": [(a,) for a in amounts],
        "balance_reply": [(n, a) for a in amounts],
        "read_back": [(n, k, Taka(5), b, a) for k in EntryKind for b in amounts for a in amounts],
        "settle_read_back": [(n, Taka(5))],
        "written": [(n, k, Taka(5)) for k in EntryKind],
        "refused_over_limit": [(n, Taka(1), b, Taka(3)) for b in amounts],
        "refused_blocked": [(n,)],
        "refused_over_cap": [(Taka(2), Taka(1))],
        "no_dues": [(n,)],
        "digits": [(a.value,) for a in amounts],
        "now_balance": [(Taka(800),), (Taka(-200),)],
        "balances": [(Taka(800), Taka(300)), (Taka(-200), Taka(300))],
        "bangla_digits": [("১২:০৫",), ("12",)],
        "genitive": [(n,), ("ফাতেমা",)],
        "balance_text": [(a,) for a in amounts],
        "customer_name": [(_KARIM, CustomerBook((_KARIM,)))],
        **_changes_and_reads_samples(amounts),
        "ask": [(f, ("করিম", "রহিম")) for f in AskField] + [(f,) for f in AskField],
    }


def _public_callables() -> dict[str, Callable[..., str]]:
    return {
        name: obj
        for module in _MODULES
        for name, obj in vars(module).items()
        if not name.startswith("_")
        and inspect.isfunction(obj)
        and obj.__module__ == module.__name__
    }


def _constants() -> dict[str, str]:
    return {
        name: obj
        for module in _MODULES
        for name, obj in vars(module).items()
        if name.isupper() and isinstance(obj, str)
    }


def _every_reply() -> list[str]:
    samples = _samples()
    functions = _public_callables()
    missing = set(functions) - set(samples)
    assert not missing, f"add sample arguments for {sorted(missing)}"
    texts = [functions[name](*args) for name, calls in samples.items() for args in calls]
    return texts + list(_constants().values())


def test_constants_are_discovered() -> None:
    assert {"DECLINE", "HANDOFF", "DID_YOU_SAY", "REJECTED", "TORN_NOTICE"} <= set(_constants())


def test_no_latin_letters_in_any_reply() -> None:
    offenders = [text for text in _every_reply() if LATIN.search(text)]
    assert offenders == []


def test_no_minus_sign_before_a_digit_in_any_reply() -> None:
    offenders = [text for text in _every_reply() if MINUS_DIGIT.search(text)]
    assert offenders == []


def test_advance_before_reads_advance_word() -> None:
    text = replies.read_back("করিম", EntryKind.CREDIT, Taka(500), Taka(-200), Taka(300))
    assert "এখন অগ্রিম ২০০ → হবে ৩০০" in text


def test_over_limit_negative_outstanding_reads_advance() -> None:
    text = replies.refused_over_limit("রহিম", Taka(1_000), Taka(-200), Taka(5_000))
    assert "এখন অগ্রিম ২০০" in text


@pytest.mark.parametrize(
    "call",
    [
        lambda: replies.no_dues(""),
        lambda: replies.balance_reply("", Taka(5)),
        lambda: replies.settle_read_back("", Taka(5)),
        lambda: replies.refused_blocked(""),
        lambda: replies.refused_over_limit("", Taka(1), Taka(1), Taka(1)),
        lambda: replies.read_back("", EntryKind.CREDIT, Taka(5), Taka(1), Taka(6)),
        lambda: replies.written("", EntryKind.CREDIT, Taka(5)),
    ],
)
def test_empty_name_raises_value_error(call: Callable[[], str]) -> None:
    with pytest.raises(ValueError, match="name"):
        call()


@pytest.mark.parametrize("bad", [0, -5])
@pytest.mark.parametrize(
    "call",
    [
        lambda b: replies.written("করিম", EntryKind.CREDIT, Taka(b)),
        lambda b: replies.settle_read_back("করিম", Taka(b)),
        lambda b: replies.refused_over_cap(Taka(b), Taka(10)),
        lambda b: replies.refused_over_limit("করিম", Taka(1), Taka(1), Taka(b)),
    ],
)
def test_non_positive_amount_raises(call: Callable[[int], str], bad: int) -> None:
    with pytest.raises(ValueError, match="positive"):
        call(bad)

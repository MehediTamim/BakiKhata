"""Exact Bangla texts for undo, correction and new-customer read-backs and their results."""

# ruff: noqa: RUF001 (Bangla digits are the expected text)
from datetime import datetime, timedelta, timezone

import pytest

from bakikhata.domain.conversation import replies_changes as rc
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka

AT = datetime(2026, 12, 11, 12, 5, tzinfo=timezone(timedelta(hours=6)))


def _shown(name: str = "করিম", amount: int = 500) -> rc.Shown:
    return rc.Shown(name, EntryKind.CREDIT, Taka(amount), AT, Taka(1_300), Taka(800))


def test_constants_are_the_plan_texts() -> None:
    assert rc.ALREADY_WRITTEN == "লেখা হয়েছে"
    assert rc.REJECTED == "ঠিক আছে, লেখা হয়নি। আবার বলুন"
    assert rc.RESTATE == "আগেরটা লেখা হয়নি; একবারে পুরো কথাটা বলুন"
    assert rc.WRITE_FAILED == "লেখা যায়নি"
    assert rc.TORN_NOTICE == "শেষ লেখাটা হয়তো পুরো হয়নি; খাতা দেখে নিন"


def test_undo_read_back_names_amount_and_balances() -> None:
    assert rc.undo_read_back(_shown()) == ("করিমের ৫০০ টাকা বাকি বাদ দিব? এখন বাকি ১,৩০০ → হবে ৮০০। হ্যাঁ?")


def test_undo_read_back_of_a_payment_says_payment() -> None:
    shown = rc.Shown("ফাতেমা", EntryKind.PAYMENT, Taka(200), AT, Taka(100), Taka(300))
    assert rc.undo_read_back(shown).startswith("ফাতেমার ২০০ টাকা জমা বাদ দিব?")


def test_undo_read_back_shows_advance_without_minus() -> None:
    shown = rc.Shown("করিম", EntryKind.PAYMENT, Taka(500), AT, Taka(-200), Taka(300))
    assert "এখন অগ্রিম ২০০ → হবে ৩০০" in rc.undo_read_back(shown)


def test_correction_read_back() -> None:
    assert rc.correction_read_back(_shown(), Taka(600)) == (
        "করিমের ৫০০ টাকা বাকি বদলে ৬০০ টাকা হবে? এখন বাকি ১,৩০০ → হবে ১,৪০০। হ্যাঁ?"
    )


def test_correction_read_back_uses_the_balance_after_the_change() -> None:
    shown = rc.Shown("করিম", EntryKind.CREDIT, Taka(500), AT, Taka(1_300), Taka(800))
    assert "এখন বাকি ১,৩০০ → হবে ১,২০০" in rc.correction_read_back(shown, Taka(400))


def test_customer_read_back() -> None:
    assert rc.customer_read_back("নাসির", Category.NEW, Taka(1_000)) == (
        "নতুন কাস্টমার নাসির, ধরন নতুন, সীমা ১,০০০ টাকা। যোগ করব? হ্যাঁ?"
    )


@pytest.mark.parametrize(
    ("category", "word"),
    [(Category.NEW, "নতুন"), (Category.REGULAR, "নিয়মিত"), (Category.BLOCKED, "বন্ধ")],
)
def test_customer_read_back_names_each_category(category: Category, word: str) -> None:
    assert f"ধরন {word}," in rc.customer_read_back("নাসির", category, Taka(500))


def test_written_texts() -> None:
    assert rc.written_undo("করিম", EntryKind.CREDIT, Taka(500)) == (
        "লেখা হয়েছে: করিমের ৫০০ টাকা বাকি বাদ গেল"
    )
    assert rc.written_correction("করিম", EntryKind.CREDIT, Taka(500), Taka(600)) == (
        "লেখা হয়েছে: করিমের ৫০০ টাকা বাকি বদলে ৬০০ টাকা হল"
    )
    assert rc.written_customer("নাসির") == "লেখা হয়েছে: নতুন কাস্টমার নাসির"


def test_no_matching_entry() -> None:
    assert rc.no_matching_entry(Taka(800)) == "আজ ৮০০ টাকার কোনো হিসাব নেই"


def test_did_you_say_wraps_the_heard_text() -> None:
    assert rc.did_you_say("করিম পাঁচশো", "করিম ৫০০ টাকা। হ্যাঁ?") == (
        "আপনি কি বললেন: “করিম পাঁচশো”? করিম ৫০০ টাকা। হ্যাঁ?"
    )


@pytest.mark.parametrize(
    "call",
    [
        lambda: rc.undo_read_back(_shown(name=" ")),
        lambda: rc.written_undo("", EntryKind.CREDIT, Taka(5)),
        lambda: rc.written_correction("", EntryKind.CREDIT, Taka(5), Taka(6)),
        lambda: rc.written_customer(""),
        lambda: rc.customer_read_back("", Category.NEW, Taka(5)),
    ],
)
def test_empty_name_raises(call: object) -> None:
    with pytest.raises(ValueError, match="name"):
        call()  # type: ignore[operator]


@pytest.mark.parametrize(
    "call",
    [
        lambda: rc.undo_read_back(_shown(amount=0)),
        lambda: rc.correction_read_back(_shown(), Taka(0)),
        lambda: rc.written_undo("করিম", EntryKind.CREDIT, Taka(-1)),
        lambda: rc.written_correction("করিম", EntryKind.CREDIT, Taka(5), Taka(0)),
        lambda: rc.no_matching_entry(Taka(0)),
        lambda: rc.customer_read_back("নাসির", Category.NEW, Taka(0)),
    ],
)
def test_non_positive_amount_raises(call: object) -> None:
    with pytest.raises(ValueError, match="positive"):
        call()  # type: ignore[operator]


def test_a_reversal_cannot_be_corrected() -> None:
    shown = rc.Shown("করিম", EntryKind.REVERSAL, Taka(500), AT, Taka(800), Taka(1_300))
    with pytest.raises(ValueError, match="reversal"):
        rc.correction_read_back(shown, Taka(600))


def test_correction_of_a_payment_lowers_the_balance_after() -> None:
    shown = rc.Shown("করিম", EntryKind.PAYMENT, Taka(500), AT, Taka(300), Taka(800))
    assert "এখন বাকি ৩০০ → হবে ২০০" in rc.correction_read_back(shown, Taka(600))

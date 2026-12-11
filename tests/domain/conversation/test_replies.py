"""Tests for the Bangla reply templates: exact sentences."""

import re

import pytest

from bakikhata.domain.conversation import replies
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.language.number_words import MAX_WORDS
from bakikhata.domain.money import Taka

LATIN = re.compile(r"[A-Za-z]")
MINUS_DIGIT = re.compile(r"-\s?[0-9০-৯]")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (500, "৫০০ টাকা (পাঁচশো)"),
        (1_100, "১,১০০ টাকা (এক হাজার একশো)"),
        (100_000, "১,০০,০০০ টাকা (এক লাখ)"),
        (-200, "২০০ টাকা (দুইশো)"),
        (19, "১৯ টাকা (উনিশ)"),
        (509, "৫০৯ টাকা"),
        (1_009, "১,০০৯ টাকা"),
        (0, "০ টাকা"),
        (MAX_WORDS + 1, "১,০০,০০,০০,০০০ টাকা"),
    ],
)
def test_taka_text(value: int, expected: str) -> None:
    assert replies.taka_text(Taka(value)) == expected


def test_taka_text_never_raises_above_max_words() -> None:
    assert "(" not in replies.taka_text(Taka(10**15 + 9))


def test_read_back_has_direction_before_and_after() -> None:
    text = replies.read_back("করিম", EntryKind.CREDIT, Taka(500), Taka(800), Taka(1_300))
    assert text == "করিম ৫০০ টাকা (পাঁচশো) বাকি নিল; এখন বাকি ৮০০ → হবে ১,৩০০। হ্যাঁ?"


def test_read_back_payment_uses_payment_word() -> None:
    text = replies.read_back("করিম", EntryKind.PAYMENT, Taka(500), Taka(800), Taka(300))
    assert "জমা দিল" in text
    assert "বাকি ৮০০ → হবে ৩০০" in text


def test_read_back_shows_advance_after_overpayment() -> None:
    text = replies.read_back("করিম", EntryKind.PAYMENT, Taka(500), Taka(300), Taka(-200))
    assert "এখন বাকি ৩০০ → হবে অগ্রিম ২০০" in text


def test_settle_read_back() -> None:
    assert replies.settle_read_back("ফাতেমা", Taka(1_100)) == (
        "ফাতেমার পুরো বাকি ১,১০০ টাকা শোধ; এখন বাকি ১,১০০ → হবে ০। হ্যাঁ?"
    )


def test_balance_reply_by_sign() -> None:
    assert replies.balance_reply("রহিম", Taka(500)) == "রহিম আপনাকে ৫০০ টাকা দেবে"
    assert replies.balance_reply("রহিম", Taka(0)) == "রহিমের কোনো বাকি নেই"
    assert replies.balance_reply("রহিম", Taka(-200)) == "আপনি রহিমকে ২০০ টাকা দেবেন (অগ্রিম)"


def test_no_dues() -> None:
    assert replies.no_dues("রহিম") == "রহিমের কোনো বাকি নেই"


def test_written_names_customer_and_kind() -> None:
    assert "করিম" in replies.written("করিম", EntryKind.CREDIT, Taka(500))
    assert replies.written("করিম", EntryKind.CREDIT, Taka(500)) != replies.written(
        "করিম", EntryKind.PAYMENT, Taka(500)
    )


def test_refused_over_limit_has_all_three_numbers() -> None:
    text = replies.refused_over_limit("রহিম", Taka(1_000), Taka(800), Taka(500))
    assert text == "রহিমের সীমা ১,০০০ টাকা, এখন বাকি ৮০০; ৫০০ যোগ করা যাবে না"


def test_refused_blocked_and_cap() -> None:
    assert "রহিম" in replies.refused_blocked("রহিম")
    text = replies.refused_over_cap(Taka(60_000), Taka(50_000))
    assert "৬০,০০০" in text
    assert "৫০,০০০" in text


def test_genitive_after_vowel_sign() -> None:
    assert replies.refused_blocked("ফাতেমা").startswith("ফাতেমার")


@pytest.mark.parametrize("field", list(AskField))
def test_every_ask_field_has_a_reply(field: AskField) -> None:
    assert replies.ask(field).strip()


def test_category_offers_new_or_regular_and_new_customer_says_customer() -> None:
    assert replies.ask(AskField.CATEGORY) == "নতুন, না নিয়মিত?"
    assert replies.ask(AskField.NEW_CUSTOMER) == "নতুন কাস্টমার যোগ করব?"


def test_ask_lists_options() -> None:
    text = replies.ask(AskField.WHICH_CUSTOMER, ("করিম", "করিমুল"))
    assert "করিম" in text
    assert "করিমুল" in text


def test_constants_exact() -> None:
    assert replies.DRAFT_CANCELLED == "আগেরটা লেখা হয়নি"


def test_an_expired_question_says_why_nothing_was_written() -> None:
    assert replies.QUESTION_EXPIRED == "প্রশ্নের সময় শেষ, আগেরটা লেখা হয়নি"
    assert replies.NOTHING_TODAY == "আজকের আর কিছু নেই"
    assert replies.PLEASE_WAIT == "একটু অপেক্ষা করুন"
    assert replies.RERECORD == "আবার রেকর্ড করুন"
    assert replies.DID_YOU_SAY.startswith("আপনি কি বললেন")
    assert replies.DECLINE.strip()
    assert replies.HANDOFF.strip()


def test_confirm_date_text_is_decision_35() -> None:
    assert replies.ask(AskField.CONFIRM_DATE) == "আজকের তারিখে লিখব?"


def test_public_number_and_name_helpers() -> None:
    assert replies.digits(100_000) == "১,০০,০০০"
    assert replies.genitive("করিম") == "করিমের"
    assert replies.genitive("ফাতেমা") == "ফাতেমার"
    assert replies.balance_text(Taka(-200)) == "অগ্রিম ২০০"
    assert replies.balance_text(Taka(800)) == "৮০০"

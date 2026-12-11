from datetime import UTC, datetime, timedelta

import pytest

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.language.follow_up import (
    ContextExpired,
    LastCustomer,
    NotFollowUp,
    UsesLast,
    resolve_follow_up,
)

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
KARIM = CustomerId("c1")
TTL = 120


def _last(age_s: int) -> LastCustomer:
    return LastCustomer(customer=KARIM, at=NOW - timedelta(seconds=age_s))


@pytest.mark.parametrize(
    "text",
    [
        "ওর ৫০০ টাকা",
        "ও আরো ২০০ নিল",
        "তাকে ১০০ লিখো",
        "উনি ৩০০ দিলেন",
        "tar 500 taka",
        "aro 200",
        "500 more",
        "ওনার বাকি কত?",
    ],
    ids=["or", "o-aro", "take", "uni-bn", "tar", "aro", "more", "onar"],
)
def test_pronoun_or_more_word_uses_last_customer_within_ttl(text: str) -> None:
    assert resolve_follow_up(text, _last(30), NOW, TTL) == UsesLast(KARIM)


def test_no_trigger_word_is_not_a_follow_up() -> None:
    assert resolve_follow_up("করিম কেমন আছে", _last(30), NOW, TTL) == NotFollowUp()


def test_trigger_must_be_a_whole_token() -> None:
    assert resolve_follow_up("moreshwar 500", _last(30), NOW, TTL) == NotFollowUp()


def test_trigger_with_punctuation_still_matches() -> None:
    assert resolve_follow_up("ওর, ৫০০", _last(30), NOW, TTL) == UsesLast(KARIM)


def test_exactly_ttl_old_is_still_valid() -> None:
    assert resolve_follow_up("ওর ৫০০", _last(120), NOW, TTL) == UsesLast(KARIM)


def test_one_second_past_ttl_is_expired() -> None:
    assert resolve_follow_up("ওর ৫০০", _last(121), NOW, TTL) == ContextExpired()


def test_missing_last_customer_is_expired() -> None:
    assert resolve_follow_up("ওর ৫০০", None, NOW, TTL) == ContextExpired()


def test_no_trigger_with_expired_context_is_still_not_follow_up() -> None:
    assert resolve_follow_up("করিম ৫০০", _last(500), NOW, TTL) == NotFollowUp()


def test_context_from_the_future_is_expired() -> None:
    assert resolve_follow_up("ওর ৫০০", _last(-5), NOW, TTL) == ContextExpired()


@pytest.mark.parametrize(
    "text",
    ["১৫০ টাকা বাকি লেখো", "500 taka baki likho", "300 dilo"],
    ids=["bn-credit", "banglish-credit", "banglish-payment"],
)
def test_amount_and_verb_without_customer_is_a_follow_up(text: str) -> None:
    assert resolve_follow_up(text, _last(30), NOW, TTL) == UsesLast(KARIM)
    assert resolve_follow_up(text, _last(500), NOW, TTL) == ContextExpired()


def test_amount_without_a_verb_is_not_a_follow_up() -> None:
    assert resolve_follow_up("৫০০ টাকা", _last(30), NOW, TTL) == NotFollowUp()


def test_verb_without_an_amount_is_not_a_follow_up() -> None:
    assert resolve_follow_up("বাকি লেখো", _last(30), NOW, TTL) == NotFollowUp()


@pytest.mark.parametrize("text", ["Show her balance", "what does he owe", "his balance", "him 200"])
def test_english_pronoun_is_a_trigger(text: str) -> None:
    assert resolve_follow_up(text, _last(30), NOW, TTL) == UsesLast(KARIM)


@pytest.mark.parametrize(
    "text", ["clear all dues", "সব বাকি শোধ", "sob baki shodh"], ids=["en", "bn", "banglish"]
)
def test_whole_balance_without_a_name_is_not_a_follow_up(text: str) -> None:
    # A nameless whole-balance sentence asks who, never guesses.
    assert resolve_follow_up(text, _last(30), NOW, TTL) == NotFollowUp()


def test_whole_balance_with_a_pronoun_still_uses_the_last_customer() -> None:
    assert resolve_follow_up("ওর সব বাকি শোধ", _last(30), NOW, TTL) == UsesLast(KARIM)

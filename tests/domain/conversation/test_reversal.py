"""Which entry an undo or correction names, and what a correction's amounts are."""

from datetime import timedelta

import pytest

from bakikhata.domain.conversation.draft import NewEntry, Undo
from bakikhata.domain.conversation.reversal import (
    CorrectionAmounts,
    NoMatch,
    NothingToday,
    Target,
    Today,
    after_reversal,
    correction_amounts,
    find_target,
)
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.language.amounts import read_amount
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka
from tests.domain.khata.builders import CREDIT, DHAKA, KARIM, NOON, PAYMENT, RAHIM, put

TODAY = Today(NOON, DHAKA)


def test_undo_picks_newest_open_entry_today() -> None:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    khata, newest = put(khata, NewEntry(RAHIM, PAYMENT, Taka(300)))
    assert find_target(khata, None, None, TODAY) == Target(newest)


def test_repeated_undo_walks_back_then_stops_at_midnight() -> None:
    yesterday = NOON - timedelta(days=1)
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(100)), yesterday)
    khata, first = put(khata, NewEntry(KARIM, CREDIT, Taka(200)))
    khata, second = put(khata, NewEntry(KARIM, CREDIT, Taka(300)))
    khata, third = put(khata, NewEntry(KARIM, CREDIT, Taka(400)))
    khata, _ = put(khata, Undo(third.id))
    khata, _ = put(khata, Undo(second.id))
    assert find_target(khata, None, None, TODAY) == Target(first)
    khata, _ = put(khata, Undo(first.id))
    assert find_target(khata, None, None, TODAY) == NothingToday()


def test_named_customer_targets_their_newest() -> None:
    khata, karim = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    khata, _ = put(khata, NewEntry(RAHIM, CREDIT, Taka(700)))
    assert find_target(khata, KARIM, None, TODAY) == Target(karim)


def test_correction_by_name_and_old_amount() -> None:
    khata, _ = put(Khata.empty(), NewEntry(RAHIM, CREDIT, Taka(800)))
    khata, wanted = put(khata, NewEntry(RAHIM, CREDIT, Taka(900)))
    khata, _ = put(khata, NewEntry(RAHIM, CREDIT, Taka(800)))
    assert find_target(khata, RAHIM, Taka(900), TODAY) == Target(wanted)


def test_two_matches_take_the_newest() -> None:
    khata, _ = put(Khata.empty(), NewEntry(RAHIM, CREDIT, Taka(800)))
    khata, newest = put(khata, NewEntry(RAHIM, CREDIT, Taka(800)))
    assert find_target(khata, RAHIM, Taka(800), TODAY) == Target(newest)


def test_no_match_names_the_amount() -> None:
    khata, _ = put(Khata.empty(), NewEntry(RAHIM, CREDIT, Taka(800)))
    assert find_target(khata, RAHIM, Taka(999), TODAY) == NoMatch(Taka(999))
    assert find_target(Khata.empty(), None, None, TODAY) == NothingToday()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ভুল হয়েছে, পাঁচশো না পাঁচ হাজার", CorrectionAmounts(Taka(500), Taka(5000))),
        ("রহিমের ৮০০ ভুল, ৬০০ হবে", CorrectionAmounts(Taka(800), Taka(600))),
        ("last ta 600 hobe", CorrectionAmounts(None, Taka(600))),
        ("ভুল হয়েছে", None),
    ],
    ids=["words-pair", "digits-pair", "new-only", "none"],
)
def test_correction_amounts(text: str, expected: CorrectionAmounts | None) -> None:
    assert correction_amounts(read_amount(normalize(text))) == expected


def test_after_reversal_of_credit_and_payment() -> None:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    khata, credit = put(khata, NewEntry(KARIM, CREDIT, Taka(300)))
    assert after_reversal(khata, credit) == Taka(500)
    khata, payment = put(khata, NewEntry(KARIM, PAYMENT, Taka(200)))
    assert after_reversal(khata, payment) == Taka(800)

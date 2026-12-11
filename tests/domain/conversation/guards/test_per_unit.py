"""Per-unit prices ask for the total; a payment's করে is not a price."""

import pytest

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.per_unit import check_per_unit
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import read


@pytest.mark.parametrize(
    "text",
    [
        "২ কেজি চাল ৬০ টাকা করে",
        "৬০ টাকা কেজি ২ কেজি",
        "কেজিতে ৬০ টাকা, ৫ কেজি নিল",
        "৩ জন ৫০০ করে",
        "৩ জনকে ৫০০ করে",
        "৫ কিস্তিতে ৫০০ করে",
        "২০ টাকা করে ৩ কেজি",
        "ফাতেমা ৫ কেজি চাল নিল কেজি ৬০ টাকা, বাকি লেখো",
        "Karim 3 kg chini nise, kg 130 taka, baki",
        "Hasan 12 ta pipe nise, ta pro 85 taka baki",
        "Record 6 packs of tea at 45 taka each on Sumon's credit",
        "শফিক দুই কেজি ডাল নিয়েছে কেজি একশো বিশ টাকা বাকিতে",
        "Anowar bhai 3 liter tel nise, liter e 190 taka, baki",
        "5 x 100 baki",
    ],
    ids=[
        "kore-after-taka", "taka-then-unit", "unit-case-ending", "jon-kore", "jonke-kore",
        "kisti-kore", "taka-kore-first", "train-kg-bn", "train-kg-latin", "train-ta-pro",
        "train-each", "train-words", "train-liter-e", "train-multiply",
    ],
)  # fmt: skip
def test_per_unit_asks_for_total(text: str) -> None:
    assert check_per_unit(read(text, Intent.ADD_CREDIT)) == AskFor(AskField.TOTAL)


@pytest.mark.parametrize(
    "text",
    [
        "করিম শোধ করে দিল ৫০০",
        "karim 500 taka shodh kore dilo",
        "পরিশোধ করে দিয়েছে ৫০০",
        "৫ কেজি চাল ৩০০ টাকা বাকি",
        "২ কেজি চিনি নিল, মোট ২৬০ টাকা",
    ],
    ids=[
        "kore-payment-bn",
        "kore-payment-latin",
        "porishodh-kore",
        "total-with-goods",
        "total-mot",
    ],
)
def test_per_unit_passes_totals_and_verb_kore(text: str) -> None:
    assert check_per_unit(read(text, Intent.ADD_PAYMENT)) == Pass()


def test_per_unit_ignores_non_entry_intents() -> None:
    assert check_per_unit(read("২ কেজি চাল ৬০ টাকা করে", Intent.BALANCE)) == Pass()

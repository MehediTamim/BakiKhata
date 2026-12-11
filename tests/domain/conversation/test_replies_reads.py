"""Exact Bangla texts for read-only answers: dues list, day summary, reminder."""

# ruff: noqa: RUF001 (Bangla digits are the expected text)
import pytest

from bakikhata.domain.conversation import replies_reads as rr
from bakikhata.domain.money import Taka


def test_dues_list_marks_those_near_the_limit() -> None:
    rows = (rr.DueRow("করিম", Taka(800), False), rr.DueRow("ফাতেমা", Taka(1_100), True))
    assert rr.dues_list(rows) == "বাকি: করিম ৮০০, ফাতেমা ১,১০০ (সীমার কাছে)"


def test_dues_list_empty() -> None:
    assert rr.dues_list(()) == "কারো বাকি নেই"


def test_dues_list_rejects_a_non_positive_row() -> None:
    with pytest.raises(ValueError, match="positive"):
        rr.dues_list((rr.DueRow("করিম", Taka(0), False),))


def test_day_summary() -> None:
    assert rr.day_summary(Taka(1_500), Taka(700), 4) == ("আজ ৪টা হিসাব: বাকি ১,৫০০ টাকা, জমা ৭০০ টাকা")


def test_day_summary_with_nothing() -> None:
    assert rr.day_summary(Taka(0), Taka(0), 0) == "আজ এখনো কোনো হিসাব নেই"


def test_day_summary_allows_a_zero_side() -> None:
    assert rr.day_summary(Taka(0), Taka(700), 1) == "আজ ১টা হিসাব: বাকি ০ টাকা, জমা ৭০০ টাকা"


def test_day_summary_rejects_negative_numbers() -> None:
    with pytest.raises(ValueError, match="negative"):
        rr.day_summary(Taka(-1), Taka(0), 1)


def test_reminder() -> None:
    assert rr.reminder("করিম", Taka(800)) == "করিমকে মনে করিয়ে দিন: ৮০০ টাকা বাকি আছে"


@pytest.mark.parametrize("bad", [0, -5])
def test_reminder_needs_a_positive_balance(bad: int) -> None:
    with pytest.raises(ValueError, match="positive"):
        rr.reminder("করিম", Taka(bad))


def test_empty_names_raise() -> None:
    with pytest.raises(ValueError, match="name"):
        rr.dues_list((rr.DueRow(" ", Taka(5), False),))
    with pytest.raises(ValueError, match="name"):
        rr.reminder("", Taka(5))

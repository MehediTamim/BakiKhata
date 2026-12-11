"""Bangla answers to read-only questions: dues list, day summary, reminder.
Takes primitives and returns text, so nothing here depends on the dialogue."""

from dataclasses import dataclass
from typing import Final

from bakikhata.domain.conversation.replies import digits
from bakikhata.domain.money import Taka

NO_DUES_AT_ALL: Final = "কারো বাকি নেই"
NOTHING_YET_TODAY: Final = "আজ এখনো কোনো হিসাব নেই"


@dataclass(frozen=True, slots=True)
class DueRow:
    name: str
    outstanding: Taka
    near_limit: bool


def _positive(amount: Taka) -> Taka:
    if amount.value <= 0:
        raise ValueError(f"amount must be positive, got {amount.value}")
    return amount


def _row(row: DueRow) -> str:
    if not row.name.strip():
        raise ValueError("name must not be empty")
    text = f"{row.name} {digits(_positive(row.outstanding).value)}"
    return f"{text} (সীমার কাছে)" if row.near_limit else text


def dues_list(rows: tuple[DueRow, ...]) -> str:
    if not rows:
        return NO_DUES_AT_ALL
    return "বাকি: " + ", ".join(_row(row) for row in rows)


def day_summary(credits: Taka, payments: Taka, count: int) -> str:
    if min(credits.value, payments.value, count) < 0:
        raise ValueError("day totals must not be negative")
    if count == 0:
        return NOTHING_YET_TODAY
    return (
        f"আজ {digits(count)}টা হিসাব: বাকি {digits(credits.value)} টাকা, জমা {digits(payments.value)} টাকা"
    )


def reminder(name: str, outstanding: Taka) -> str:
    if not name.strip():
        raise ValueError("name must not be empty")
    return f"{name}কে মনে করিয়ে দিন: {digits(_positive(outstanding).value)} টাকা বাকি আছে"

"""Whole-khata read queries: last entry, dues, and today's totals."""

from datetime import timedelta

from bakikhata.domain.conversation.draft import NewEntry, Undo
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata import queries
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.money import Taka
from tests.domain.khata.builders import CREDIT, DHAKA, KARIM, NOON, PAYMENT, RAHIM, put

KALAM = CustomerId("c03")


def test_last_entry_is_the_newest_money_line() -> None:
    assert queries.last_entry(Khata.empty().lines) is None
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    khata, newest = put(khata, NewEntry(RAHIM, PAYMENT, Taka(300)))
    assert queries.last_entry(khata.lines) == newest


def test_dues_sorted_positive_only() -> None:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    khata, _ = put(khata, NewEntry(RAHIM, CREDIT, Taka(900)))
    khata, _ = put(khata, NewEntry(KALAM, PAYMENT, Taka(100)))
    khata, _ = put(khata, NewEntry(CustomerId("c04"), CREDIT, Taka(500)))
    khata, _ = put(khata, NewEntry(CustomerId("c05"), CREDIT, Taka(50)))
    khata, _ = put(khata, NewEntry(CustomerId("c05"), PAYMENT, Taka(50)))
    book = (KARIM, RAHIM, KALAM, CustomerId("c04"), CustomerId("c05"))
    assert queries.dues(khata.lines, book) == (
        (RAHIM, Taka(900)),
        (KARIM, Taka(500)),
        (CustomerId("c04"), Taka(500)),
    )


def test_day_totals_skip_reversed() -> None:
    yesterday = NOON - timedelta(days=1)
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(1000)), yesterday)
    khata, _ = put(khata, NewEntry(KARIM, CREDIT, Taka(500)))
    khata, undone = put(khata, NewEntry(RAHIM, CREDIT, Taka(700)))
    khata, _ = put(khata, NewEntry(RAHIM, PAYMENT, Taka(200)))
    khata, _ = put(khata, Undo(undone.id))
    assert queries.day_totals(khata.lines, NOON, DHAKA) == queries.DayTotals(
        Taka(500), Taka(200), 2
    )

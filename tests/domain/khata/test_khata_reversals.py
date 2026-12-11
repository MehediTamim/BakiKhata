"""Undo and correction: today's unreversed entries only, where today is the Dhaka day.
Also the programming errors record raises when the use case did not check first."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest

from bakikhata.domain.conversation.draft import Correction, NewEntry, Proposal, Undo
from bakikhata.domain.khata.entry import Entry, EntryId
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.money import Taka
from tests.domain.khata.builders import (
    CREDIT,
    DHAKA,
    KARIM,
    NOON,
    PAYMENT,
    RAHIM,
    REVERSAL,
    confirm,
    put,
)


def test_undo_reverses_newest_unreversed_today() -> None:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    khata, newest = put(khata, NewEntry(RAHIM, PAYMENT, Taka(300)))
    assert khata.last_unreversed_today(NOON, DHAKA) == newest
    khata, reversal = put(khata, Undo(newest.id))
    assert (reversal.kind, reversal.reverses) == (REVERSAL, newest.id)
    assert (reversal.customer, reversal.amount) == (RAHIM, Taka(300))
    assert khata.outstanding(RAHIM) == Taka(0)
    assert khata.outstanding(KARIM) == Taka(500)


def test_repeated_undo_walks_back_and_stops_at_day_boundary() -> None:
    yesterday = NOON - timedelta(days=1)
    khata, old = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(100)), yesterday)
    khata, first = put(khata, NewEntry(KARIM, CREDIT, Taka(200)))
    khata, second = put(khata, NewEntry(KARIM, CREDIT, Taka(300)))
    undone = []
    while (target := khata.last_unreversed_today(NOON, DHAKA)) is not None:
        undone.append(target.id)
        khata, _ = put(khata, Undo(target.id))
    assert undone == [second.id, first.id]
    assert khata.outstanding(KARIM) == Taka(100)
    with pytest.raises(ValueError, match="today"):
        khata.record(confirm(Undo(old.id), NOON, "d-old"), DHAKA)


def test_dhaka_day_boundary_not_utc() -> None:
    late = datetime(2026, 12, 10, 23, 50, tzinfo=DHAKA)
    early = datetime(2026, 12, 11, 0, 5, tzinfo=DHAKA)
    now = datetime(2026, 12, 10, 18, 10, tzinfo=UTC)  # 00:10 Dhaka, still the 10th in UTC
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(800)), late)
    khata, todays = put(khata, NewEntry(KARIM, CREDIT, Taka(50)), early)
    assert khata.entries_today(now, DHAKA) == (todays,)
    assert khata.last_unreversed_today(now, DHAKA) == todays
    khata, _ = put(khata, Undo(todays.id), now)
    assert khata.last_unreversed_today(now, DHAKA) is None


def test_utc_stamped_undo_after_dhaka_midnight_refuses_yesterday() -> None:
    late = datetime(2026, 12, 10, 23, 50, tzinfo=DHAKA)
    khata, yesterdays = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(800)), late)
    utc_now = datetime(2026, 12, 10, 18, 10, tzinfo=UTC)  # 00:10 Dhaka on the 11th
    with pytest.raises(ValueError, match="today"):
        khata.record(confirm(Undo(yesterdays.id), utc_now, "d-late"), DHAKA)


def test_utc_stamped_undo_accepts_an_entry_from_the_same_dhaka_day() -> None:
    dawn = datetime(2026, 12, 11, 5, 0, tzinfo=DHAKA)  # 23:00 UTC on the 10th
    khata, entry = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(300)), dawn)
    utc_now = datetime(2026, 12, 11, 1, 0, tzinfo=UTC)  # 07:00 Dhaka on the 11th
    khata, lines = khata.record(confirm(Undo(entry.id), utc_now, "d-dawn"), DHAKA)
    (reversal,) = lines
    assert isinstance(reversal, Entry)
    assert reversal.reverses == entry.id
    assert khata.outstanding(KARIM) == Taka(0)


def test_correction_appends_reversal_and_new_entry() -> None:
    khata, wrong = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    assert khata.today_entries_for(KARIM, Taka(500), NOON, DHAKA) == (wrong,)
    fix = confirm(Correction(wrong.id, Taka(5_000)), NOON, "d-fix")
    khata, lines = khata.record(fix, DHAKA)
    reversal, fixed = lines
    assert isinstance(reversal, Entry)
    assert isinstance(fixed, Entry)
    assert (reversal.kind, reversal.amount, reversal.reverses) == (REVERSAL, Taka(500), wrong.id)
    assert (fixed.kind, fixed.amount, fixed.customer) == (CREDIT, Taka(5_000), KARIM)
    assert khata.outstanding(KARIM) == Taka(5_000)
    assert khata.today_entries_for(KARIM, Taka(500), NOON, DHAKA) == ()
    assert khata.today_entries_for(KARIM, Taka(5_000), NOON, DHAKA) == (fixed,)


def test_same_correction_draft_twice_appends_once() -> None:
    khata, wrong = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    fix = confirm(Correction(wrong.id, Taka(5_000)), NOON, "d-fix")
    once, appended = khata.record(fix, DHAKA)
    twice, again = once.record(fix, DHAKA)
    assert len(appended) == 2
    assert again == ()
    assert twice == once
    assert twice.outstanding(KARIM) == Taka(5_000)


@pytest.mark.parametrize("make", [Undo, lambda t: Correction(t, Taka(10))], ids=["undo", "fix"])
def test_record_rejects_an_invalid_reversal_target(make: Callable[[EntryId], Proposal]) -> None:
    khata, entry = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    khata, reversal = put(khata, Undo(entry.id))
    for target in (EntryId("e999999"), reversal.id, entry.id):
        with pytest.raises(ValueError, match="cannot reverse"):
            khata.record(confirm(make(target), NOON, f"d-{target}"), DHAKA)


def test_correction_rejects_a_non_positive_amount() -> None:
    khata, entry = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    with pytest.raises(ValueError, match="new entry"):
        khata.record(confirm(Correction(entry.id, Taka(0)), NOON, "d-fix"), DHAKA)

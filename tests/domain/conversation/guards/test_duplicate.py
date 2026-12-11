from dataclasses import replace
from datetime import timedelta

from bakikhata.domain.conversation.draft import AskField, Undo
from bakikhata.domain.conversation.guards.duplicate import check_duplicate
from bakikhata.domain.conversation.guards.result import Confirm, Pass
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.settings import Settings
from tests.domain.conversation.guards.entry_builders import check_for, khata_with
from tests.domain.khata.builders import DHAKA, NOON, put

CONFIRM = Confirm(AskField.CONFIRM_DUPLICATE)


def test_duplicate_confirms_within_window_inclusive() -> None:
    khata = khata_with(EntryKind.CREDIT, 500)
    base = check_for(EntryKind.CREDIT, 500, khata=khata)
    at_60 = replace(base, now=NOON + timedelta(seconds=60))
    at_61 = replace(base, now=NOON + timedelta(seconds=61))
    assert check_duplicate(at_60, Settings()) == CONFIRM
    assert check_duplicate(at_61, Settings()) == Pass()


def test_an_entry_from_the_future_is_not_a_duplicate() -> None:
    khata = khata_with(EntryKind.CREDIT, 500, NOON + timedelta(seconds=30))
    assert check_duplicate(check_for(EntryKind.CREDIT, 500, khata=khata), Settings()) == Pass()


def test_reversed_entry_is_not_a_duplicate() -> None:
    khata = khata_with(EntryKind.CREDIT, 500)
    target = khata.last_unreversed_today(NOON, DHAKA)
    assert target is not None
    khata, _ = put(khata, Undo(target.id), NOON + timedelta(seconds=5))
    check = replace(check_for(EntryKind.CREDIT, 500, khata=khata), now=NOON + timedelta(seconds=10))
    assert check_duplicate(check, Settings()) == Pass()


def test_other_amount_or_kind_is_not_a_duplicate() -> None:
    khata = khata_with(EntryKind.CREDIT, 500)
    other_amount = check_for(EntryKind.CREDIT, 400, khata=khata)
    other_kind = check_for(EntryKind.PAYMENT, 500, khata=khata)
    assert check_duplicate(other_amount, Settings()) == Pass()
    assert check_duplicate(other_kind, Settings()) == Pass()

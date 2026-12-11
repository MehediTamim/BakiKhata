"""Builders for the draft-guard tests: a regular customer Karim who owes 800 at noon."""

from datetime import datetime

from bakikhata.domain.conversation.draft import NewEntry
from bakikhata.domain.conversation.guards.entry_check import EntryCheck
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from tests.domain.khata.builders import KARIM, NOON, put


def check_for(
    kind: EntryKind, amount: int, outstanding: int = 800, khata: Khata | None = None
) -> EntryCheck:
    entry = NewEntry(KARIM, kind, Taka(amount))
    return EntryCheck(entry, Category.REGULAR, Taka(outstanding), khata or Khata.empty(), NOON)


def khata_with(kind: EntryKind, amount: int, at: datetime = NOON) -> Khata:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, kind, Taka(amount)), at)
    return khata

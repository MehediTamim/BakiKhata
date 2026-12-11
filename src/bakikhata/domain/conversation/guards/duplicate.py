"""Asks before writing the same customer, kind and amount again within the duplicate window,
unless the earlier entry was reversed."""

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.entry_check import EntryCheck
from bakikhata.domain.conversation.guards.result import Confirm, Pass
from bakikhata.domain.khata import queries
from bakikhata.domain.settings import Settings


def check_duplicate(check: EntryCheck, settings: Settings) -> Confirm | Pass:
    entries = queries.entries(check.khata.lines)
    reversed_ids = {entry.reverses for entry in entries if entry.reverses is not None}
    new = check.entry
    for entry in entries:
        age_s = (check.now - entry.at).total_seconds()
        same = (entry.customer, entry.kind, entry.amount) == (new.customer, new.kind, new.amount)
        if same and entry.id not in reversed_ids and 0 <= age_s <= settings.duplicate_window_s:
            return Confirm(AskField.CONFIRM_DUPLICATE)
    return Pass()

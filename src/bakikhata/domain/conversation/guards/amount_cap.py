"""Refuses an amount above the cap: too large to be a spoken slip."""

from bakikhata.domain.conversation.guards.entry_check import EntryCheck
from bakikhata.domain.conversation.guards.result import OverCap, Pass, Refuse
from bakikhata.domain.settings import Settings


def check_cap(check: EntryCheck, settings: Settings) -> Refuse | Pass:
    if check.entry.amount > settings.amount_cap:
        return Refuse(OverCap(check.entry.amount, settings.amount_cap))
    return Pass()

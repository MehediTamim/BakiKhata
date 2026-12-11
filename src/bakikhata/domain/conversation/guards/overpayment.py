"""Asks before a payment larger than what the customer owes; the extra becomes an advance."""

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.entry_check import EntryCheck
from bakikhata.domain.conversation.guards.result import Confirm, Pass
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.settings import Settings


def check_overpayment(check: EntryCheck, settings: Settings) -> Confirm | Pass:
    del settings  # same signature as the other draft guards
    if check.entry.kind is EntryKind.PAYMENT and check.entry.amount > check.outstanding:
        return Confirm(AskField.CONFIRM_OVERPAYMENT)
    return Pass()

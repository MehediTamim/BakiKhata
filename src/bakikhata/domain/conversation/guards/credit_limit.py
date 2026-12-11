"""Refuses a credit that would take the customer past the limit of their category, or any
credit for a blocked customer. A payment is never refused here."""

from bakikhata.domain.conversation.guards.entry_check import EntryCheck
from bakikhata.domain.conversation.guards.result import Pass, Refuse
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Allowed, check_credit
from bakikhata.domain.settings import Settings


def check_limit(check: EntryCheck, settings: Settings) -> Refuse | Pass:
    if check.entry.kind is not EntryKind.CREDIT:
        return Pass()
    verdict = check_credit(
        check.category, check.outstanding, check.entry.amount, settings.credit_limits
    )
    if isinstance(verdict, Allowed):
        return Pass()
    return Refuse(verdict)

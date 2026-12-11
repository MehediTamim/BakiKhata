"""Stage A guard: what an entry still lacks, asked in a fixed order.
Customer first, then direction, then amount; a settle in full has no amount to ask."""

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.pending import PendingEntry


def check_required(pending: PendingEntry) -> Pass | AskFor:
    if pending.customer is None:
        return AskFor(AskField.CUSTOMER)
    if pending.kind is None:
        return AskFor(AskField.DIRECTION)
    if pending.amount is None and not pending.settle_in_full:
        return AskFor(AskField.AMOUNT)
    return Pass()

"""Scope guard: a message outside the shop's ledger is declined politely."""

from bakikhata.domain.conversation.guards.result import Decline, Pass
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import Reading


def check_scope(reading: Reading) -> Decline | Pass:
    return Decline() if reading.intent is Intent.OTHER else Pass()

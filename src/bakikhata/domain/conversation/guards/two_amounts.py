"""Two amounts in one entry: ask which one, never pick or add them."""

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.intent import ENTRY_INTENTS
from bakikhata.domain.conversation.reading import Reading
from bakikhata.domain.language.amounts import Several


def check_two_amounts(reading: Reading) -> AskFor | Pass:
    if reading.intent in ENTRY_INTENTS and isinstance(reading.amount, Several):
        return AskFor(AskField.ONE_ENTRY)
    return Pass()

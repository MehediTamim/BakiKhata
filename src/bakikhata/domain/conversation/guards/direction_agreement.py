"""The model's direction and the verb lexicon's must agree, or the app asks.
Strength does not matter: a noun that agrees ("বাকি") is enough."""

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.intent import ENTRY_INTENTS, Intent
from bakikhata.domain.conversation.reading import Reading
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.language.direction import Direction

_MODEL = {Intent.ADD_CREDIT: EntryKind.CREDIT, Intent.ADD_PAYMENT: EntryKind.PAYMENT}
_LEXICON = {Direction.CREDIT: EntryKind.CREDIT, Direction.PAYMENT: EntryKind.PAYMENT}


def entry_kind(reading: Reading) -> EntryKind | None:
    wanted = _MODEL.get(reading.intent)
    found = _LEXICON.get(reading.direction.direction) if reading.direction.direction else None
    return wanted if wanted is not None and wanted is found else None


def check_direction(reading: Reading) -> AskFor | Pass:
    if reading.intent not in ENTRY_INTENTS or entry_kind(reading) is not None:
        return Pass()
    return AskFor(AskField.DIRECTION)

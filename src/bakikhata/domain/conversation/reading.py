"""One normalized sentence with its amount and direction read once, shared by the guards.
Code reads the numbers and the verbs; the model's intent is only a proposal."""

from dataclasses import dataclass

from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.language.amounts import AmountReading, read_amount
from bakikhata.domain.language.direction import DirectionReading, read_direction
from bakikhata.domain.language.normalize import normalize

_EDGE = ",.;:!?।\"'()"


@dataclass(frozen=True, slots=True)
class Reading:
    text: str
    intent: Intent
    amount: AmountReading
    direction: DirectionReading


def read(raw: str, intent: Intent) -> Reading:
    text = normalize(raw)
    return Reading(text, intent, read_amount(text), read_direction(text))


def tokens(text: str) -> tuple[str, ...]:
    stripped = (token.strip(_EDGE) for token in text.split())
    return tuple(token for token in stripped if token)

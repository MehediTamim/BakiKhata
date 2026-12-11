"""The embedding shortcut rule: nearest-example features to an intent, or None.
It never answers add_customer and never decides a direction the lexicon did not read."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from bakikhata.application.ports import Neighbour
from bakikhata.domain.conversation.intent import ENTRY_INTENTS, Intent
from bakikhata.domain.language.direction import Direction, read_direction
from bakikhata.domain.settings import RouterSettings

ENTRY_LABEL: Final = "entry"
_BY_DIRECTION: Final = {Direction.CREDIT: Intent.ADD_CREDIT, Direction.PAYMENT: Intent.ADD_PAYMENT}


@dataclass(frozen=True, slots=True)
class Features:
    label: str  # "entry" for add_credit and add_payment, else the top neighbour's intent value
    top1: float
    margin: float  # top1 minus the best neighbour of another label, else minus the last one


def _label(neighbour: Neighbour) -> str:
    return ENTRY_LABEL if neighbour.intent in ENTRY_INTENTS else neighbour.intent.value


def features(neighbours: Sequence[Neighbour]) -> Features | None:
    if not neighbours:
        return None
    top = neighbours[0]
    label = _label(top)
    others = [n.similarity for n in neighbours if _label(n) != label]
    rival = max(others) if others else neighbours[-1].similarity
    return Features(label, top.similarity, top.similarity - rival)


def shortcut_intent(found: Features, text: str, settings: RouterSettings) -> Intent | None:
    floor = settings.shortcut_min_top1
    if floor is None or found.top1 < floor or found.margin < settings.shortcut_min_margin:
        return None
    if found.label == ENTRY_LABEL:  # direction comes from the lexicon, never from the neighbours
        direction = read_direction(text).direction
        return None if direction is None else _BY_DIRECTION[direction]
    intent = Intent(found.label)
    return None if intent is Intent.ADD_CUSTOMER else intent

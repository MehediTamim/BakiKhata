"""One record per turn for the trace. It carries no message text, transcript or
phone number by construction; the one opt-in exception is `text`
(BAKIKHATA_TRACE_TEXT), which is phone-masked and capped."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class TurnRecord:
    route: Literal["messages", "voice"]
    outcome: str  # a Behaviour value, or an ErrorOut.error kind
    elapsed_ms: int
    tier: str | None = None
    guards: tuple[str, ...] = ()
    customer_source: str | None = None
    model_failure: str | None = None
    text_chars: int | None = None  # the length only, never the text
    intent: str | None = None
    direction: str | None = None
    amount_kind: str | None = None
    awaiting: str | None = None
    wrote: bool = False
    answering: bool = False
    turn: str | None = None  # the turn id the reply carries to the page
    text: str | None = None  # only when BAKIKHATA_TRACE_TEXT is on: masked, capped
    source: str | None = None  # "text" (typed) or "voice" (spoken); None when unknown


TurnSink = Callable[[TurnRecord], None]


_RECORDED = "bakikhata_turn_recorded"


def mark_recorded(error: Exception) -> None:
    """Tag an error that already left its turn record, so the error replies add no second one."""
    setattr(error, _RECORDED, True)


def was_recorded(error: Exception) -> bool:
    return getattr(error, _RECORDED, False) is True

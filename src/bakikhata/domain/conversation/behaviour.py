"""The five things the system can do with a message, and how guard results pick one.
Decline, then refuse, then ask, then do; a confirmation rides on the read-back."""

from collections.abc import Sequence
from enum import Enum

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import (
    AskFor,
    Confirm,
    Decline,
    GuardResult,
    OverCap,
    Pass,
    Refuse,
)
from bakikhata.domain.khata.policy import Blocked, OverLimit


class Behaviour(Enum):
    DO = "do"
    ASK = "ask"
    DECLINE = "decline"
    REFUSE = "refuse"
    HANDOFF = "handoff"


_ORDER: tuple[type, ...] = (Decline, Refuse, AskFor, Confirm)


def decide(results: Sequence[GuardResult]) -> GuardResult:
    """The strongest result; the first one of its class in list order; nothing means Pass."""
    for kind in _ORDER:
        for result in results:
            if isinstance(result, kind):
                return result
    return Pass()


def confirmations(results: Sequence[GuardResult]) -> tuple[AskField, ...]:
    return tuple(result.field for result in results if isinstance(result, Confirm))


def behaviour_of(result: GuardResult) -> Behaviour:
    match result:
        case Pass():
            return Behaviour.DO
        case Decline():
            return Behaviour.DECLINE
        case Refuse():
            return Behaviour.REFUSE
        case AskFor() | Confirm():
            return Behaviour.ASK


def describe(result: GuardResult) -> str:
    """A short label for Reply.why, such as ask:amount or refuse:over_limit."""
    match result:
        case AskFor(field):
            return f"ask:{field.value}"
        case Confirm(field):
            return f"confirm:{field.value}"
        case Refuse(reason):
            return f"refuse:{_REASONS[type(reason)]}"
        case _:
            return type(result).__name__.lower()


_REASONS: dict[type, str] = {OverCap: "over_cap", OverLimit: "over_limit", Blocked: "blocked"}

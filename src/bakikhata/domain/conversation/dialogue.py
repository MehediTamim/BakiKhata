"""The read-back dialogue: turns the shopkeeper's reply to a pending draft into an outcome.
The only place a ConfirmedDraft is made: an exact, non-questioning yes inside the draft's TTL."""

from dataclasses import replace
from datetime import datetime

from bakikhata.domain.conversation.dialogue_states import (
    Agreed,
    AmountChanged,
    Answer,
    AskAgain,
    AwaitingField,
    AwaitingYesNo,
    Confirmed,
    DialogueClock,
    DialogueState,
    Expired,
    FieldFilled,
    Idle,
    NotAnAnswer,
    Rejected,
)
from bakikhata.domain.conversation.dialogue_words import NO_WORDS, YES_WORDS
from bakikhata.domain.conversation.draft import ConfirmedDraft, NewEntry
from bakikhata.domain.conversation.fields import answer_field
from bakikhata.domain.language.amounts import One, read_amount
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka

__all__ = [
    "Agreed",
    "AmountChanged",
    "Answer",
    "AskAgain",
    "AwaitingField",
    "AwaitingYesNo",
    "Confirmed",
    "DialogueClock",
    "DialogueState",
    "Expired",
    "FieldFilled",
    "Idle",
    "NotAnAnswer",
    "Rejected",
    "answer",
]

_TRAILING = " ।.!?"


def answer(state: AwaitingYesNo | AwaitingField, text: str, now: DialogueClock) -> Answer:
    if _expired(state.asked_at, now):
        return Expired(state.draft if isinstance(state, AwaitingYesNo) else state.pending)
    if isinstance(state, AwaitingField):
        return answer_field(state, text)
    normalized = normalize(text)
    reply = normalized.rstrip(_TRAILING)
    if reply in YES_WORDS and "?" in normalized:
        return AskAgain(state.draft)
    if reply in YES_WORDS:
        return Confirmed(ConfirmedDraft(state.draft, now.now))
    if reply in NO_WORDS:
        return Rejected()
    return _change_amount(state, reply)


def _expired(asked_at: datetime, clock: DialogueClock) -> bool:
    """Inclusive TTL: an answer at exactly draft_ttl_s seconds still counts."""
    for name, moment in (("now", clock.now), ("asked_at", asked_at)):
        if moment.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware")
    age_s = (clock.now - asked_at).total_seconds()
    if age_s < 0:
        raise ValueError("answer is dated before the question (clock skew)")
    return age_s > clock.draft_ttl_s


def _change_amount(state: AwaitingYesNo, reply: str) -> AmountChanged | NotAnAnswer:
    word, _, rest = reply.partition(" ")
    amount = _one_amount(rest.lstrip(", "))
    entry = state.draft.proposal
    if word not in NO_WORDS or state.followups_used != 0 or amount is None:
        return NotAnAnswer(state.draft)
    if not isinstance(entry, NewEntry) or amount == entry.amount:
        return NotAnAnswer(state.draft)
    return AmountChanged(replace(state.draft, proposal=replace(entry, amount=amount)))


def _one_amount(text: str) -> Taka | None:
    reading = read_amount(text)
    return reading.amount if isinstance(reading, One) else None

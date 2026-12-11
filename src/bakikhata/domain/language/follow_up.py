"""Pronoun and "more" follow-ups: ও, ওর, আরো resolve to the last customer for a short time.
Time is passed in; a stale, missing or future-dated context is reported, never guessed.
A sentence with an amount and a direction verb but no name also counts ("১৫০ টাকা বাকি লেখো").
Text-only: call it only when no customer was resolved from the text, since a named customer wins."""

from dataclasses import dataclass
from datetime import datetime

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.language.amounts import NoAmount, WholeBalance, read_amount
from bakikhata.domain.language.direction import read_direction
from bakikhata.domain.language.normalize import normalize

_TRIGGERS = frozenset(
    {
        *("ও", "ওর", "ওরে", "তার", "তাকে", "উনি", "ওনার", "আরো", "আরও"),
        *("uni", "or", "tar", "take", "aro", "more", "he", "she", "him", "her", "his"),
    }
)
_EDGE_PUNCTUATION = ".,;:!?\"'()[]।"


@dataclass(frozen=True, slots=True)
class LastCustomer:
    customer: CustomerId
    at: datetime


@dataclass(frozen=True, slots=True)
class UsesLast:
    customer: CustomerId


@dataclass(frozen=True, slots=True)
class NotFollowUp:
    pass


@dataclass(frozen=True, slots=True)
class ContextExpired:
    pass


FollowUp = UsesLast | NotFollowUp | ContextExpired


def _has_trigger(text: str) -> bool:
    tokens = (token.strip(_EDGE_PUNCTUATION).lower() for token in text.split())
    return any(token in _TRIGGERS for token in tokens)


def _amount_and_verb(text: str) -> bool:
    shaped = normalize(text)
    amount = read_amount(shaped)
    # A whole balance is too big to guess a customer for; it needs a name or a pronoun.
    return (
        not isinstance(amount, NoAmount | WholeBalance)
        and read_direction(shaped).direction is not None
    )


def resolve_follow_up(text: str, last: LastCustomer | None, now: datetime, ttl_s: int) -> FollowUp:
    if not (_has_trigger(text) or _amount_and_verb(text)):
        return NotFollowUp()
    if last is None:
        return ContextExpired()
    age_s = (now - last.at).total_seconds()
    if age_s < 0 or age_s > ttl_s:  # negative age means clock skew
        return ContextExpired()
    return UsesLast(last.customer)

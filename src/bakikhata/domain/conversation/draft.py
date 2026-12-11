"""Drafts: what the shopkeeper is asked to confirm, and the confirmed form the khata accepts.
Also the closed list of things the system can ask for, shared by replies and the dialogue."""

import math
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Literal

from bakikhata.domain.customers.customer import CustomerId, Name
from bakikhata.domain.khata.entry import EntryId, EntryKind, Tier
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka


@dataclass(frozen=True, slots=True)
class NewEntry:
    """A credit or a payment; a reversal is only ever made by Undo or Correction."""

    customer: CustomerId
    kind: EntryKind
    amount: Taka


@dataclass(frozen=True, slots=True)
class Undo:
    target: EntryId


@dataclass(frozen=True, slots=True)
class Correction:
    target: EntryId
    new_amount: Taka


@dataclass(frozen=True, slots=True)
class NewCustomer:
    customer_id: CustomerId
    name: Name
    category: Category


Proposal = NewEntry | Undo | Correction | NewCustomer


@dataclass(frozen=True, slots=True)
class Draft:
    id: str
    proposal: Proposal
    raw_input: str
    source: Literal["text", "voice"]
    created_at: datetime
    confidence: float | None = None
    tier: Tier | None = None

    def __post_init__(self) -> None:
        # type() is float keeps int and bool out; a NaN would pass every comparison silently.
        c = self.confidence
        if c is not None and not (type(c) is float and math.isfinite(c) and 0.0 <= c <= 1.0):
            raise ValueError(f"confidence must be None or a float in [0, 1], got {c!r}")


class ConfirmedDraft:
    """A draft the shopkeeper said yes to; the only thing Khata.record accepts.

    Only conversation/dialogue.py creates one, after reading the draft back and hearing a yes.
    A plain sealed class, not a dataclass: dataclasses.replace and copy.replace must not be
    able to make a changed copy, which would carry a draft nobody heard read back.
    """

    __slots__ = ("_confirmed_at", "_draft")
    _draft: Draft
    _confirmed_at: datetime

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("ConfirmedDraft cannot be subclassed")

    def __init__(self, draft: Draft, confirmed_at: datetime) -> None:
        object.__setattr__(self, "_draft", draft)
        object.__setattr__(self, "_confirmed_at", confirmed_at)

    @property
    def draft(self) -> Draft:
        return self._draft

    @property
    def confirmed_at(self) -> datetime:
        return self._confirmed_at

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"ConfirmedDraft is read-only: {name}")

    def __delattr__(self, name: str) -> None:
        raise AttributeError(f"ConfirmedDraft is read-only: {name}")

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ConfirmedDraft):
            return NotImplemented
        return (self._draft, self._confirmed_at) == (other._draft, other._confirmed_at)

    def __hash__(self) -> int:
        return hash((self._draft, self._confirmed_at))

    def __repr__(self) -> str:
        return f"ConfirmedDraft(draft={self._draft!r}, confirmed_at={self._confirmed_at!r})"


class AskField(Enum):
    AMOUNT = "amount"
    CUSTOMER = "customer"
    WHICH_CUSTOMER = "which_customer"
    DIRECTION = "direction"
    TOTAL = "total"
    ONE_ENTRY = "one_entry"
    CONFIRM_NAME = "confirm_name"
    NEW_CUSTOMER = "new_customer"
    FULL_NAME = "full_name"
    CATEGORY = "category"
    CONFIRM_DATE = "confirm_date"
    CONFIRM_OVERPAYMENT = "confirm_overpayment"
    CONFIRM_DUPLICATE = "confirm_duplicate"
    REPEAT = "repeat"
    INTENT = "intent"

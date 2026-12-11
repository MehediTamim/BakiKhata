"""The lines of the khata: money entries (credit, payment, reversal) and customer additions.
Every line is a frozen fact with its own id and the hash of the line before it."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import NewType

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka

EntryId = NewType("EntryId", str)


class EntryKind(Enum):
    CREDIT = "credit"
    PAYMENT = "payment"
    REVERSAL = "reversal"


class Tier(Enum):
    """Which reader produced the draft."""

    RULES = "rules"
    LLM = "llm"


@dataclass(frozen=True, slots=True)
class Entry:
    id: EntryId
    at: datetime
    customer: CustomerId
    kind: EntryKind
    amount: Taka
    draft_id: str
    raw_input: str
    source: str
    reverses: EntryId | None
    confidence: float | None
    tier: Tier | None
    prev_hash: str


@dataclass(frozen=True, slots=True)
class CustomerAdded:
    id: EntryId
    at: datetime
    customer: CustomerId
    name: str
    category: Category
    draft_id: str
    prev_hash: str


Line = Entry | CustomerAdded

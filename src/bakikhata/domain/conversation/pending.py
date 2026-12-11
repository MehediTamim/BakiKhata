"""Half-built entries and customers: what is known so far while a field is still asked.
A Draft exists only when everything is known, so these never reach the khata."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from bakikhata.domain.conversation.draft import AskField, Draft, Proposal
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import EntryKind, Tier
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka

ANSWERABLE = frozenset(
    {
        AskField.AMOUNT,
        AskField.TOTAL,
        AskField.CUSTOMER,
        AskField.WHICH_CUSTOMER,
        AskField.DIRECTION,
        AskField.CONFIRM_NAME,
        AskField.NEW_CUSTOMER,
        AskField.FULL_NAME,
        AskField.CATEGORY,
    }
)
# Tap choices: they cost the shopkeeper no typing, so they do not use up the one follow-up.
FREE_ASKS = frozenset({AskField.NEW_CUSTOMER, AskField.CATEGORY})


@dataclass(frozen=True, slots=True)
class Origin:
    """Where the sentence came from; carried unchanged into the draft."""

    raw_input: str
    source: Literal["text", "voice"]
    created_at: datetime
    confidence: float | None
    tier: Tier | None

    def draft(self, draft_id: str, proposal: Proposal) -> Draft:
        return Draft(
            draft_id, proposal, self.raw_input, self.source, self.created_at,
            self.confidence, self.tier,
        )  # fmt: skip


@dataclass(frozen=True, slots=True)
class PendingEntry:
    """`new_name` is a said name that matched nobody.
    `answered` holds the fields already asked and filled, so none is asked twice."""

    intent: Intent
    customer: CustomerId | None
    kind: EntryKind | None
    amount: Taka | None
    origin: Origin
    settle_in_full: bool = False
    past_date: bool = False
    new_name: str | None = None
    answered: frozenset[AskField] = frozenset()


@dataclass(frozen=True, slots=True)
class PendingCustomer:
    name_text: str | None
    category: Category | None
    origin: Origin


Pending = PendingEntry | PendingCustomer


def may_ask(field: AskField, used: int, max_followups: int) -> bool:
    return field in FREE_ASKS or used < max_followups


def spend(field: AskField, used: int) -> int:
    return used if field in FREE_ASKS else used + 1

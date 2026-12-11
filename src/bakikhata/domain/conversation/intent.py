"""What the shopkeeper wants done, as the model proposes it.
A proposal carries text only: amounts and customers are decided by code."""

from dataclasses import dataclass
from enum import Enum

from bakikhata.domain.khata.entry import Tier


class Intent(Enum):
    ADD_CREDIT = "add_credit"
    ADD_PAYMENT = "add_payment"
    BALANCE = "balance"
    LIST_DUES = "list_dues"
    UNDO_LAST = "undo_last"
    CORRECT_LAST = "correct_last"
    DAILY_SUMMARY = "daily_summary"
    REMINDER_DRAFT = "reminder_draft"
    ADD_CUSTOMER = "add_customer"
    UNCLEAR = "unclear"
    OTHER = "other"


ENTRY_INTENTS = frozenset({Intent.ADD_CREDIT, Intent.ADD_PAYMENT})
REVERSAL_INTENTS = frozenset({Intent.UNDO_LAST, Intent.CORRECT_LAST})
READ_INTENTS = frozenset(
    {Intent.BALANCE, Intent.LIST_DUES, Intent.DAILY_SUMMARY, Intent.REMINDER_DRAFT}
)


@dataclass(frozen=True, slots=True)
class IntentProposal:
    """A proposal, never a number: customer_text and amount_text are quoted, not parsed."""

    intent: Intent
    customer_text: str
    amount_text: str
    tier: Tier

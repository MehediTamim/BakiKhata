"""The dialogue's states and outcomes, kept apart so fields.py and dialogue.py can share them.
dialogue.py re-exports every name here; import them from there."""

from dataclasses import dataclass
from datetime import datetime

from bakikhata.domain.conversation.draft import AskField, ConfirmedDraft, Draft
from bakikhata.domain.conversation.pending import Pending
from bakikhata.domain.customers.customer_book import CustomerBook


@dataclass(frozen=True, slots=True)
class Idle:
    pass


@dataclass(frozen=True, slots=True)
class AwaitingYesNo:
    draft: Draft
    asked_at: datetime
    followups_used: int


@dataclass(frozen=True, slots=True)
class AwaitingField:
    """`choices` is whom a customer answer may name: the ambiguous candidates for
    WHICH_CUSTOMER and CONFIRM_NAME, the shop book for CUSTOMER. None: nobody can be picked."""

    pending: Pending
    field: AskField
    asked_at: datetime
    followups_used: int
    choices: CustomerBook | None = None


DialogueState = Idle | AwaitingYesNo | AwaitingField


@dataclass(frozen=True, slots=True)
class DialogueClock:
    now: datetime
    draft_ttl_s: int

    def __post_init__(self) -> None:
        # type() rather than isinstance(): bool is an int, and NaN compares false to everything.
        if type(self.draft_ttl_s) is not int or self.draft_ttl_s <= 0:
            raise ValueError(f"draft_ttl_s must be a positive int, got {self.draft_ttl_s!r}")


@dataclass(frozen=True, slots=True)
class Confirmed:
    confirmed: ConfirmedDraft


@dataclass(frozen=True, slots=True)
class Rejected:
    """A no to the read-back, to CONFIRM_NAME or to NEW_CUSTOMER."""


@dataclass(frozen=True, slots=True)
class Agreed:
    """A yes to NEW_CUSTOMER: the caller starts adding the customer."""


@dataclass(frozen=True, slots=True)
class AmountChanged:
    """A reply of "না, ৬০০": the same draft with the new amount, read back again.

    It spends the draft's one follow-up. The caller owns that counter and moves to
    AwaitingYesNo(draft, now, followups_used + 1); this module never increments it.
    """

    draft: Draft


@dataclass(frozen=True, slots=True)
class FieldFilled:
    pending: Pending


@dataclass(frozen=True, slots=True)
class NotAnAnswer:
    """The draft or pending entry is dropped; the reply says DRAFT_CANCELLED.

    The caller calls `answer` first and routes read-only questions only
    after this comes back, so a question is never taken for an answer.
    """

    cancelled: Draft | Pending


@dataclass(frozen=True, slots=True)
class Expired:
    draft: Draft | Pending


@dataclass(frozen=True, slots=True)
class AskAgain:
    """A questioning yes ("জি?") is not consent: ask the same question again.

    The caller keeps the pending state as it is, asked_at included, so the TTL is not extended.
    """

    draft: Draft | Pending


Answer = (
    Confirmed | Rejected | Agreed | AmountChanged | FieldFilled | NotAnAnswer | Expired | AskAgain
)

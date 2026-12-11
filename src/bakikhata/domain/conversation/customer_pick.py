"""Picks the customer of a message: a name in the sentence, then the last customer, then the model.
The model's name is only ever a hint: it must appear in the sentence, and code looks it up."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.customers.customer import Customer, CustomerId
from bakikhata.domain.customers.customer_book import Ambiguous, CustomerBook, Found
from bakikhata.domain.khata import queries
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.language.follow_up import (
    LastCustomer,
    NotFollowUp,
    UsesLast,
    resolve_follow_up,
)
from bakikhata.domain.language.normalize import normalize


@dataclass(frozen=True, slots=True)
class PickContext:
    book: CustomerBook
    last: LastCustomer | None
    now: datetime
    ttl_s: int
    recent: tuple[CustomerId, ...] = ()  # offered as choices when nobody is named


@dataclass(frozen=True, slots=True)
class Picked:
    customer: Customer
    source: Literal["said", "context"]


@dataclass(frozen=True, slots=True)
class NewName:
    name: str


CustomerPick = Picked | NewName | AskFor

RECENT_CHATS = 3  # how many recent customers are offered when nobody is named
_ASK_CUSTOMER = AskFor(AskField.CUSTOMER)


def last_customer(khata: Khata) -> LastCustomer | None:
    """The customer of the newest money entry; customer-added lines do not count."""
    entries = queries.entries(khata.lines)
    return LastCustomer(entries[-1].customer, entries[-1].at) if entries else None


def recent_customers(khata: Khata, count: int) -> tuple[CustomerId, ...]:
    """The last distinct customers of money entries, newest first."""
    seen: list[CustomerId] = []
    for entry in reversed(queries.entries(khata.lines)):
        if entry.customer not in seen:
            seen.append(entry.customer)
        if len(seen) == count:
            break
    return tuple(seen)


def pick_customer(
    text: str, model_name: str, context: PickContext, offer_new: bool
) -> CustomerPick:
    scanned = context.book.scan(text)
    if isinstance(scanned, Found):
        return Picked(scanned.customer, "said")
    if isinstance(scanned, Ambiguous):
        return AskFor(AskField.WHICH_CUSTOMER, scanned.candidates)
    if name := _model_hint(text, model_name, context):
        return _from_model(name, context.book, offer_new)
    followed = resolve_follow_up(text, context.last, context.now, context.ttl_s)
    if isinstance(followed, UsesLast):
        return Picked(context.book.get(followed.customer), "context")
    if context.recent:
        return AskFor(AskField.CUSTOMER, tuple(context.book.get(c) for c in context.recent))
    return _ASK_CUSTOMER


def _model_hint(text: str, model_name: str, context: PickContext) -> str:
    """The model name if the sentence contains it; an invented name or a pronoun is dropped."""
    name = normalize(model_name)
    if not name or name not in text:
        return ""
    is_pronoun = resolve_follow_up(name, None, context.now, context.ttl_s) != NotFollowUp()
    return "" if is_pronoun else name


def _from_model(name: str, book: CustomerBook, offer_new: bool) -> CustomerPick:
    match = book.lookup(name)
    if isinstance(match, Found):
        return Picked(match.customer, "said")
    if isinstance(match, Ambiguous):
        return AskFor(AskField.WHICH_CUSTOMER, match.candidates)
    if close := book.near(name):
        return AskFor(AskField.CONFIRM_NAME, close)
    return NewName(name) if offer_new else _ASK_CUSTOMER

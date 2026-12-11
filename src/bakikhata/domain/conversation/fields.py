"""Turns the reply to one asked field into a filled pending entry, or into nothing.
Each field takes the one thing it asked for; anything else cancels (NotAnAnswer)."""

from collections.abc import Callable
from dataclasses import replace

from bakikhata.domain.conversation.dialogue_states import (
    Agreed,
    Answer,
    AskAgain,
    AwaitingField,
    FieldFilled,
    NotAnAnswer,
    Rejected,
)
from bakikhata.domain.conversation.dialogue_words import NO_WORDS, YES_WORDS
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.pending import PendingCustomer, PendingEntry
from bakikhata.domain.customers.category_words import read_category_reply
from bakikhata.domain.customers.customer_book import CustomerBook, Found
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.language.amounts import One, read_amount
from bakikhata.domain.language.direction import Direction, read_direction
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka

_TRAILING = " ।.!?"
_KIND = {Direction.CREDIT: EntryKind.CREDIT, Direction.PAYMENT: EntryKind.PAYMENT}


def _reply(text: str) -> str:
    return normalize(text).rstrip(_TRAILING)


def _questioning(text: str) -> bool:
    return "?" in normalize(text)


def _one_amount(reply: str) -> Taka | None:
    reading = read_amount(reply)
    return reading.amount if isinstance(reading, One) else None


def _amount(state: AwaitingField, text: str) -> Answer:
    amount = _one_amount(_reply(text))
    if amount is None or not isinstance(state.pending, PendingEntry):
        return NotAnAnswer(state.pending)
    return FieldFilled(replace(state.pending, amount=amount))


def _pick(choices: CustomerBook, reply: str) -> Found | None:
    if NO_WORDS.intersection(reply.split()):
        return None  # "করিম না" turns করিম down; it does not pick him
    match = choices.scan(reply)
    return match if isinstance(match, Found) else None


def _customer(state: AwaitingField, text: str) -> Answer:
    pending = state.pending
    found = None if state.choices is None else _pick(state.choices, _reply(text))
    if found is None or not isinstance(pending, PendingEntry):
        return NotAnAnswer(pending)
    return FieldFilled(replace(pending, customer=found.customer.id))


def _direction(state: AwaitingField, text: str) -> Answer:
    direction = read_direction(_reply(text)).direction
    if direction is None or not isinstance(state.pending, PendingEntry):
        return NotAnAnswer(state.pending)
    return FieldFilled(replace(state.pending, kind=_KIND[direction]))


def _confirm_name(state: AwaitingField, text: str) -> Answer:
    reply, pending = _reply(text), state.pending
    choices = () if state.choices is None else state.choices.customers
    if reply in NO_WORDS:
        return Rejected()
    if reply not in YES_WORDS:
        return _customer(state, text)
    if _questioning(text):
        return AskAgain(pending)
    if len(choices) != 1 or not isinstance(pending, PendingEntry):
        return NotAnAnswer(pending)
    return FieldFilled(replace(pending, customer=choices[0].id))


def _new_customer(state: AwaitingField, text: str) -> Answer:
    reply = _reply(text)
    if reply in YES_WORDS:
        return AskAgain(state.pending) if _questioning(text) else Agreed()
    return Rejected() if reply in NO_WORDS else NotAnAnswer(state.pending)


def _full_name(state: AwaitingField, text: str) -> Answer:
    name = text.strip().strip(_TRAILING)
    pending = state.pending
    if not name or _reply(text) in YES_WORDS | NO_WORDS or not isinstance(pending, PendingCustomer):
        return NotAnAnswer(pending)
    return FieldFilled(replace(pending, name_text=name))  # case kept; the guard judges it


def _category(state: AwaitingField, text: str) -> Answer:
    category = read_category_reply(text)
    pending = state.pending
    if category in (None, Category.BLOCKED) or not isinstance(pending, PendingCustomer):
        return NotAnAnswer(pending)
    return FieldFilled(replace(pending, category=category))


_FIELDS: dict[AskField, Callable[[AwaitingField, str], Answer]] = {
    AskField.AMOUNT: _amount,
    AskField.TOTAL: _amount,
    AskField.CUSTOMER: _customer,
    AskField.WHICH_CUSTOMER: _customer,
    AskField.DIRECTION: _direction,
    AskField.CONFIRM_NAME: _confirm_name,
    AskField.NEW_CUSTOMER: _new_customer,
    AskField.FULL_NAME: _full_name,
    AskField.CATEGORY: _category,
}


def answer_field(state: AwaitingField, text: str) -> Answer:
    """Takes the raw reply and normalizes it itself."""
    read = _FIELDS.get(state.field)
    outcome = NotAnAnswer(state.pending) if read is None else read(state, text)
    if isinstance(outcome, FieldFilled) and isinstance(outcome.pending, PendingEntry):
        answered = outcome.pending.answered | {state.field}
        return FieldFilled(replace(outcome.pending, answered=answered))
    return outcome

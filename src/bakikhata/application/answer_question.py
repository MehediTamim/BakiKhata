"""Answer a read-only question (balance, dues, today, reminder) straight from the khata.
Nothing is pending afterwards: the session stays idle and no line is written."""

from bakikhata.application.session import Label, Reply, Request, Session, Why
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.customer_pick import (
    RECENT_CHATS,
    PickContext,
    Picked,
    last_customer,
    pick_customer,
    recent_customers,
)
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.conversation.reading import Reading
from bakikhata.domain.conversation.replies import ask, balance_reply, customer_name, no_dues
from bakikhata.domain.conversation.replies_reads import DueRow, day_summary, dues_list, reminder
from bakikhata.domain.customers.customer import Customer
from bakikhata.domain.khata import queries
from bakikhata.domain.khata.policy import near_limit
from bakikhata.domain.money import Taka


def answer_question(request: Request, reading: Reading, proposal: IntentProposal) -> Reply:
    intent = reading.intent
    if intent is Intent.LIST_DUES:
        return _done(dues_list(_due_rows(request)), Label(intent))
    if intent is Intent.DAILY_SUMMARY:
        return _done(_today(request), Label(intent))
    return _about_customer(request, reading, proposal)


def _about_customer(request: Request, reading: Reading, proposal: IntentProposal) -> Reply:
    settings = request.shop.settings
    context = PickContext(
        request.book,
        last_customer(request.khata),
        request.now,
        settings.context_ttl_s,
        recent_customers(request.khata, RECENT_CHATS),
    )
    picked = pick_customer(reading.text, proposal.customer_text, context, offer_new=False)
    if not isinstance(picked, Picked):
        # offer_new=False never yields NewName, so anything else is a question to the shopkeeper.
        field = picked.field if isinstance(picked, AskFor) else AskField.CUSTOMER
        choices = picked.choices if isinstance(picked, AskFor) else ()
        return _asked(request, reading.intent, field, choices)
    customer = picked.customer
    owed = request.khata.outstanding(customer.id)
    name = customer_name(customer, request.book)
    if reading.intent is Intent.BALANCE:
        text = balance_reply(name, owed)
    else:
        text = reminder(name, owed) if owed.value > 0 else no_dues(name)
    return _done(text, Label(reading.intent, customer.id), Why(customer_source=picked.source))


def _today(request: Request) -> str:
    totals = queries.day_totals(request.khata.lines, request.now, request.shop.tz)
    return day_summary(totals.credits, totals.payments, totals.count)


def _due_rows(request: Request) -> tuple[DueRow, ...]:
    book = request.book
    owing = queries.dues(request.khata.lines, tuple(c.id for c in book.customers))
    return tuple(_row(request, book.get(cid), owed) for cid, owed in owing)


def _row(request: Request, customer: Customer, owed: Taka) -> DueRow:
    limits = request.shop.settings.credit_limits
    near = near_limit(customer.category, owed, limits)
    return DueRow(customer_name(customer, request.book), owed, near)


def _asked(
    request: Request, intent: Intent, field: AskField, choices: tuple[Customer, ...]
) -> Reply:
    options = tuple(customer_name(c, request.book) for c in choices)
    return Reply(Behaviour.ASK, ask(field, options), Session(), Label(intent, ask_for=field))


def _done(text: str, label: Label, why: Why = Why()) -> Reply:  # noqa: B008
    return Reply(Behaviour.DO, text, Session(), label, why)

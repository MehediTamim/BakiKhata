"""Turn a guard's "ask for X" into a reply and the dialogue state that waits for the answer.
Asking costs the one follow-up; when it is spent the shopkeeper is told to say it all at once."""

from bakikhata.application.session import Label, Reply, Request, Session
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingField, AwaitingYesNo
from bakikhata.domain.conversation.draft import AskField, Draft
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.conversation.guards.speech_confidence import needs_did_you_say
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import ANSWERABLE, Pending, PendingEntry, may_ask, spend
from bakikhata.domain.conversation.replies import ask, customer_name
from bakikhata.domain.conversation.replies_changes import RESTATE, did_you_say
from bakikhata.domain.customers.customer_book import CustomerBook

_UNLABELLED_INTENT = frozenset({AskField.DIRECTION, AskField.INTENT})


def ask_reply(request: Request, pending: Pending, ask_for: AskFor, used: int) -> Reply:
    label = _label(pending, ask_for.field)
    limit = request.shop.settings.budget.max_followups
    if not may_ask(ask_for.field, used, limit):
        return Reply(Behaviour.ASK, RESTATE, Session(), label)
    if ask_for.field not in ANSWERABLE:
        return Reply(Behaviour.ASK, ask(ask_for.field), Session(), label)
    text = ask(ask_for.field, _options(request, ask_for))
    state = AwaitingField(
        pending, ask_for.field, request.now, spend(ask_for.field, used), _choices(request, ask_for)
    )
    return Reply(Behaviour.ASK, text, Session(state, text), label)


def awaiting_yes(request: Request, draft: Draft, text: str, used: int) -> Session:
    message = request.message
    threshold = request.shop.settings.asr_min_confidence
    if needs_did_you_say(message.source, message.confidence, threshold):
        text = did_you_say(message.text, text)
    return Session(AwaitingYesNo(draft, request.now, used), prompt=text)


def _options(request: Request, ask_for: AskFor) -> tuple[str, ...]:
    return tuple(customer_name(c, request.book) for c in ask_for.choices)


def _choices(request: Request, ask_for: AskFor) -> CustomerBook | None:
    if ask_for.field is AskField.CUSTOMER:
        return request.book  # recent names are only shown; any customer may still be named
    return CustomerBook(ask_for.choices) if ask_for.choices else None


def _label(pending: Pending, field: AskField) -> Label:
    if not isinstance(pending, PendingEntry):
        return Label(Intent.ADD_CUSTOMER, new_customer_name=pending.name_text, ask_for=field)
    intent = None if field in _UNLABELLED_INTENT else pending.intent
    amount = pending.amount if intent is not None else None
    return Label(intent, pending.customer, amount, field)

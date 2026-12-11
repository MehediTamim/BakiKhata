"""Send an understood sentence to the use case for its intent. Its own module so take_message,
answer_read_back and write_confirmed can all call it without importing each other."""

from bakikhata.application.add_customer import propose_customer
from bakikhata.application.answer_question import answer_question
from bakikhata.application.propose_entry import propose_entry
from bakikhata.application.propose_reversal import propose_reversal
from bakikhata.application.session import Label, Reply, Request, Session, Why
from bakikhata.application.understand import ModelFailed, Understood
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import Decline
from bakikhata.domain.conversation.guards.scope import check_scope
from bakikhata.domain.conversation.intent import (
    ENTRY_INTENTS,
    READ_INTENTS,
    REVERSAL_INTENTS,
    Intent,
    IntentProposal,
)
from bakikhata.domain.conversation.reading import Reading, read
from bakikhata.domain.conversation.replies import DECLINE, ask


def route(request: Request, understood: Understood) -> Reply:
    if isinstance(understood, ModelFailed):
        return _ask_intent(Why(model_failure=understood.reason))
    reading = read(request.message.text, understood.intent)
    if isinstance(check_scope(reading), Decline):
        label = Label(Intent.OTHER)
        return Reply(Behaviour.DECLINE, DECLINE, Session(), label, Why(understood.tier))
    return _by_intent(request, reading, understood)


def _by_intent(request: Request, reading: Reading, proposal: IntentProposal) -> Reply:
    intent = proposal.intent
    if intent in ENTRY_INTENTS:
        return propose_entry(request, reading, proposal)
    if intent in REVERSAL_INTENTS:
        return propose_reversal(request, reading, proposal)
    if intent in READ_INTENTS:
        return answer_question(request, reading, proposal)
    if intent is Intent.ADD_CUSTOMER:
        return propose_customer(request, reading, proposal)
    return _ask_intent(Why(proposal.tier))


def _ask_intent(why: Why) -> Reply:
    label = Label(ask_for=AskField.INTENT)
    return Reply(Behaviour.ASK, ask(AskField.INTENT), Session(), label, why)

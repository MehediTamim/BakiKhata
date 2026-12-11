"""Turn the shopkeeper's reply to a waiting question into the next reply and session.
Only a plain yes inside the TTL writes; every other outcome writes nothing."""

from dataclasses import replace

from bakikhata.application.add_customer import continue_customer, start_from_entry
from bakikhata.application.answer_question import answer_question
from bakikhata.application.asking import ask_reply
from bakikhata.application.judge_entry import recheck_entry
from bakikhata.application.propose_entry import continue_entry
from bakikhata.application.route import route
from bakikhata.application.session import Reply, Request, Session
from bakikhata.application.understand import ModelFailed, understand
from bakikhata.application.write_confirmed import write_confirmed
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import (
    Agreed,
    AmountChanged,
    Answer,
    AskAgain,
    AwaitingField,
    AwaitingYesNo,
    Confirmed,
    DialogueClock,
    Expired,
    FieldFilled,
    Idle,
    Rejected,
    answer,
)
from bakikhata.domain.conversation.dialogue_words import is_reply_word
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.conversation.intent import READ_INTENTS
from bakikhata.domain.conversation.pending import PendingCustomer, PendingEntry
from bakikhata.domain.conversation.reading import read
from bakikhata.domain.conversation.replies import DRAFT_CANCELLED, QUESTION_EXPIRED
from bakikhata.domain.conversation.replies_changes import REJECTED
from bakikhata.domain.language.normalize import normalize

_Waiting = AwaitingYesNo | AwaitingField


def answer_read_back(request: Request, session: Session) -> Reply:
    state = session.dialogue
    if isinstance(state, Idle):
        raise ValueError("nothing is waiting for an answer")
    clock = DialogueClock(request.now, request.shop.settings.draft_ttl_s)
    outcome = answer(state, request.message.text, clock)
    match outcome:
        case Confirmed(confirmed):
            return write_confirmed(request, confirmed, session)
        case FieldFilled(pending):
            return _filled(request, pending, state, session)
        case AmountChanged(draft):
            return recheck_entry(request, draft, state.followups_used)
        case AskAgain():
            return Reply(Behaviour.ASK, session.prompt, session)
        case _:
            return _turned_away(request, outcome, state, session)


def _turned_away(request: Request, outcome: Answer, state: _Waiting, session: Session) -> Reply:
    match outcome:
        case Rejected():
            return _rejected(request, state)
        case Agreed():
            return _agreed(request, state)
        case Expired():
            return _cancelled_then(request, is_reply_word(request.message.text))
        case _:
            return _not_an_answer(request, session)


def _rejected(request: Request, state: _Waiting) -> Reply:
    pending = state.pending if isinstance(state, AwaitingField) else None
    if (
        isinstance(state, AwaitingField)
        and state.field is AskField.CONFIRM_NAME
        and isinstance(pending, PendingEntry)
        and pending.new_name
    ):
        return ask_reply(request, pending, AskFor(AskField.NEW_CUSTOMER), state.followups_used)
    return Reply(Behaviour.DO, REJECTED, Session())


def _agreed(request: Request, state: _Waiting) -> Reply:
    if not (isinstance(state, AwaitingField) and isinstance(state.pending, PendingEntry)):
        raise ValueError("only a waiting entry can be answered with a yes to a new customer")
    return start_from_entry(request, state.pending)


def _filled(
    request: Request, pending: PendingEntry | PendingCustomer, state: _Waiting, session: Session
) -> Reply:
    used = state.followups_used
    if isinstance(pending, PendingEntry):
        return continue_entry(request, pending, used)
    reply = continue_customer(request, pending, used)
    if isinstance(reply.session.dialogue, Idle):
        return reply
    # PendingCustomer has no resume field, so the session carries it across these turns.
    return replace(reply, session=replace(reply.session, resume=session.resume))


def _cancelled_then(request: Request, lone_word: bool) -> Reply:
    if lone_word:
        return Reply(Behaviour.DO, f"{QUESTION_EXPIRED}; আবার বলুন", Session())
    understood = understand(
        normalize(request.message.text), request.message.source, request.shop, request.now
    )
    return _prefixed(route(request, understood), QUESTION_EXPIRED)


def _not_an_answer(request: Request, session: Session) -> Reply:
    message = request.message
    understood = understand(normalize(message.text), message.source, request.shop, request.now)
    if not isinstance(understood, ModelFailed) and understood.intent in READ_INTENTS:
        reading = read(message.text, understood.intent)
        reply = answer_question(request, reading, understood)
        # The question is answered and the waiting prompt is asked again.
        # A read that asks the very same question (which customer) already shows it: once only.
        text = reply.text if session.prompt in reply.text else f"{reply.text} {session.prompt}"
        return replace(reply, text=text, session=session)
    return _prefixed(route(request, understood))


def _prefixed(reply: Reply, prefix: str = DRAFT_CANCELLED) -> Reply:
    return replace(reply, text=f"{prefix}। {reply.text}")

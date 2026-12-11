"""The one entry point for a typed or transcribed message: text in, a reply and session out.
A waiting dialogue gets the message as its answer; otherwise it is a new sentence to route."""

from dataclasses import replace

from bakikhata.application.answer_read_back import answer_read_back
from bakikhata.application.route import route
from bakikhata.application.session import Message, Reply, Request, Session, Shop, request_for
from bakikhata.application.understand import understand
from bakikhata.domain.conversation.dialogue import Idle
from bakikhata.domain.conversation.replies_changes import TORN_NOTICE
from bakikhata.domain.language.normalize import normalize


def take_message(message: Message, session: Session, shop: Shop) -> Reply:
    loaded = shop.store.load()
    request = request_for(message, shop, loaded.khata)
    reply = _handle(request, session)
    return replace(reply, notice=TORN_NOTICE) if loaded.torn_tail_bytes > 0 else reply


def _handle(request: Request, session: Session) -> Reply:
    if not isinstance(session.dialogue, Idle):
        reply = answer_read_back(request, session)
        return replace(reply, why=replace(reply.why, answering=True))
    message = request.message
    understood = understand(normalize(message.text), message.source, request.shop, request.now)
    return route(request, understood)

"""Write a confirmed draft and say what happened. After a new customer, the sentence that
needed him is run again over the new khata, so the shopkeeper does not repeat it."""

from dataclasses import replace

from bakikhata.application.commit import AlreadyWritten, TargetGone, Written, commit
from bakikhata.application.route import route
from bakikhata.application.session import Label, Message, Reply, Request, Session, Why, request_for
from bakikhata.application.understand import understand
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.draft import (
    ConfirmedDraft,
    Draft,
    NewCustomer,
    NewEntry,
    Undo,
)
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.replies import NOTHING_TODAY, customer_name, written
from bakikhata.domain.conversation.replies_changes import (
    ALREADY_WRITTEN,
    written_correction,
    written_customer,
    written_undo,
)
from bakikhata.domain.khata.entry import Entry, EntryId
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.language.normalize import normalize


def write_confirmed(request: Request, confirmed: ConfirmedDraft, session: Session) -> Reply:
    result = commit(confirmed, request.shop)
    if isinstance(result, AlreadyWritten):
        return _done(ALREADY_WRITTEN, Label())
    if isinstance(result, TargetGone):
        return _done(NOTHING_TODAY, Label())
    text, label = _said(request, confirmed, result)
    reply = replace(_done(text, label), why=Why(wrote=True))
    if session.resume is None or not isinstance(confirmed.draft.proposal, NewCustomer):
        return reply
    again = _resumed(request, confirmed.draft, session.resume, result.khata)
    return replace(again, text=f"{text}। {again.text}", why=replace(again.why, wrote=True))


def _done(text: str, label: Label) -> Reply:
    return Reply(Behaviour.DO, text, Session(), label)


def _said(request: Request, confirmed: ConfirmedDraft, result: Written) -> tuple[str, Label]:
    proposal = confirmed.draft.proposal
    book = request.book
    if isinstance(proposal, NewEntry):
        name = customer_name(book.get(proposal.customer), book)
        label = Label(Intent.ADD_CREDIT, proposal.customer, proposal.amount)
        return written(name, proposal.kind, proposal.amount), label
    if isinstance(proposal, NewCustomer):
        label = Label(Intent.ADD_CUSTOMER, proposal.customer_id)
        return written_customer(proposal.name.value), label
    old = _entry(result.khata, proposal.target)
    name = customer_name(book.get(old.customer), book)
    if isinstance(proposal, Undo):
        return written_undo(name, old.kind, old.amount), Label(Intent.UNDO_LAST, old.customer)
    text = written_correction(name, old.kind, old.amount, proposal.new_amount)
    return text, Label(Intent.CORRECT_LAST, old.customer, proposal.new_amount)


def _entry(khata: Khata, target: EntryId) -> Entry:
    for line in khata.lines:
        if isinstance(line, Entry) and line.id == target:
            return line
    raise ValueError(f"written line refers to a missing entry: {target}")


def _resumed(request: Request, draft: Draft, sentence: str, khata: Khata) -> Reply:
    message = Message(sentence, draft.source, draft.confidence)
    fresh = request_for(message, request.shop, khata)
    understood = understand(normalize(sentence), draft.source, request.shop, fresh.now)
    return route(fresh, understood)

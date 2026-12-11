"""Turn an undo or a correction sentence into a read-back of the earlier entry it would cancel.
Only today's open entries can be targeted; an earlier day is handed to the shopkeeper."""

from dataclasses import dataclass

from bakikhata.application.asking import awaiting_yes
from bakikhata.application.session import Label, Reply, Request, Session, Why, draft_id, origin_of
from bakikhata.domain.conversation.behaviour import Behaviour, decide, describe
from bakikhata.domain.conversation.draft import AskField, Correction, NewEntry, Undo
from bakikhata.domain.conversation.guards.amount_cap import check_cap
from bakikhata.domain.conversation.guards.credit_limit import check_limit
from bakikhata.domain.conversation.guards.entry_check import EntryCheck
from bakikhata.domain.conversation.guards.overpayment import check_overpayment
from bakikhata.domain.conversation.guards.past_date import mentions_past
from bakikhata.domain.conversation.guards.result import Confirm, GuardResult, Refuse
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.conversation.reading import Reading
from bakikhata.domain.conversation.replies import (
    HANDOFF,
    NOTHING_TODAY,
    ask,
    customer_name,
    refused_blocked,
    refused_over_cap,
    refused_over_limit,
)
from bakikhata.domain.conversation.replies_changes import (
    Shown,
    correction_read_back,
    no_matching_entry,
    undo_read_back,
)
from bakikhata.domain.conversation.reversal import (
    NoMatch,
    NothingToday,
    Target,
    Today,
    after_reversal,
    correction_amounts,
    find_target,
)
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.customers.customer_book import Ambiguous, Found
from bakikhata.domain.khata import queries
from bakikhata.domain.khata.entry import Entry
from bakikhata.domain.khata.policy import Blocked, OverLimit
from bakikhata.domain.money import Taka


@dataclass(frozen=True, slots=True)
class _Said:
    text: str
    label: Label
    behaviour: Behaviour = Behaviour.DO


def propose_reversal(request: Request, reading: Reading, proposal: IntentProposal) -> Reply:
    label = Label(proposal.intent)
    if mentions_past(reading.text):
        return Reply(Behaviour.HANDOFF, HANDOFF, Session(), label)
    match request.book.scan(reading.text):
        case Ambiguous(candidates):
            names = tuple(customer_name(c, request.book) for c in candidates)
            text = ask(AskField.WHICH_CUSTOMER, names)
            return Reply(
                Behaviour.ASK,
                text,
                Session(),
                Label(proposal.intent, None, None, AskField.WHICH_CUSTOMER),
            )
        case Found(customer):
            who: CustomerId | None = customer.id
        case _:
            who = None
    if proposal.intent is Intent.UNDO_LAST:
        return _undo(request, proposal, who)
    return _correct(request, reading, proposal, who)


def _undo(request: Request, proposal: IntentProposal, who: CustomerId | None) -> Reply:
    label = Label(Intent.UNDO_LAST, who)
    match find_target(request.khata, who, None, Today(request.now, request.shop.tz)):
        case Target(entry):
            text = undo_read_back(_shown(request, entry))
            return _read_back(request, proposal, Undo(entry.id), _Said(text, label))
        case _:
            return Reply(Behaviour.DO, NOTHING_TODAY, Session(), label)


def _correct(
    request: Request, reading: Reading, proposal: IntentProposal, who: CustomerId | None
) -> Reply:
    label = Label(Intent.CORRECT_LAST, who)
    amounts = correction_amounts(reading.amount)
    if amounts is None:
        return _ask_amount(label)
    label = Label(Intent.CORRECT_LAST, who, amounts.new)
    match find_target(request.khata, who, amounts.old, Today(request.now, request.shop.tz)):
        case NothingToday():
            return Reply(Behaviour.DO, NOTHING_TODAY, Session(), label)
        case NoMatch(amount):
            return Reply(Behaviour.DO, no_matching_entry(amount), Session(), label)
        case Target(entry):
            if entry.amount == amounts.new:
                return _ask_amount(label)
            return _guarded(request, proposal, entry, (amounts.new, label))


def _guarded(
    request: Request, proposal: IntentProposal, target: Entry, new: tuple[Taka, Label]
) -> Reply:
    new_amount, label = new
    check = EntryCheck(
        NewEntry(target.customer, target.kind, new_amount),
        request.book.get(target.customer).category,
        after_reversal(request.khata, target),
        request.khata,
        request.now,
    )
    settings = request.shop.settings
    results = (
        check_cap(check, settings),
        check_limit(check, settings),
        check_overpayment(check, settings),
    )
    verdict = decide(results)
    why = Why(tier=proposal.tier, guards=(describe(verdict),))
    if isinstance(verdict, Refuse):
        text = _refusal(request, target, verdict)
        return Reply(Behaviour.REFUSE, text, Session(), label, why)
    text = correction_read_back(_shown(request, target), new_amount)
    said = _confirmed(text, label, verdict)
    return _read_back(request, proposal, Correction(target.id, new_amount), said)


def _read_back(
    request: Request, proposal: IntentProposal, change: Undo | Correction, said: "_Said"
) -> Reply:
    draft = origin_of(request, proposal.tier).draft(draft_id(request), change)
    session = awaiting_yes(request, draft, said.text, 0)
    return Reply(said.behaviour, session.prompt, session, said.label, Why(tier=proposal.tier))


def _confirmed(text: str, label: Label, verdict: GuardResult) -> "_Said":
    """A confirmation rides in front of the read-back; one yes writes."""
    if not isinstance(verdict, Confirm):
        return _Said(text, label)
    asked = Label(label.intent, label.customer, label.amount, verdict.field)
    return _Said(f"{ask(verdict.field)} {text}", asked, Behaviour.ASK)


def _ask_amount(label: Label) -> Reply:
    shown = Label(label.intent, label.customer, None, AskField.AMOUNT)
    return Reply(Behaviour.ASK, ask(AskField.AMOUNT), Session(), shown)


def _shown(request: Request, entry: Entry) -> Shown:
    name = customer_name(request.book.get(entry.customer), request.book)
    at = entry.at.astimezone(request.shop.tz)
    before = request.khata.outstanding(entry.customer)
    alike = [
        other
        for other in queries.open_today(request.khata.lines, request.now, request.shop.tz)
        if other.customer == entry.customer and other.amount == entry.amount
    ]
    after = after_reversal(request.khata, entry)
    return Shown(name, entry.kind, entry.amount, at, before, after, show_time=len(alike) > 1)


def _refusal(request: Request, target: Entry, verdict: Refuse) -> str:
    name = customer_name(request.book.get(target.customer), request.book)
    match verdict.reason:
        case OverLimit(limit, outstanding, requested):
            return refused_over_limit(name, limit, outstanding, requested)
        case Blocked():
            return refused_blocked(name)
        case cap:
            return refused_over_cap(cap.amount, cap.cap)

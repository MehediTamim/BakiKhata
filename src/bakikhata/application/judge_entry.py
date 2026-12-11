"""Stage B for an entry that is complete: refuse it, or read it back with any warnings in front.
The amount is the typed one or, for a settle in full, the balance the khata computes."""

from collections.abc import Sequence
from dataclasses import dataclass

from bakikhata.application.asking import ask_reply, awaiting_yes
from bakikhata.application.session import Label, Reply, Request, Session, Why, draft_id
from bakikhata.domain.conversation.behaviour import Behaviour, confirmations, decide, describe
from bakikhata.domain.conversation.draft import AskField, Draft, NewEntry
from bakikhata.domain.conversation.guards.amount_cap import check_cap
from bakikhata.domain.conversation.guards.credit_limit import check_limit
from bakikhata.domain.conversation.guards.duplicate import check_duplicate
from bakikhata.domain.conversation.guards.entry_check import EntryCheck
from bakikhata.domain.conversation.guards.overpayment import check_overpayment
from bakikhata.domain.conversation.guards.past_date import mentions_past
from bakikhata.domain.conversation.guards.required_fields import check_required
from bakikhata.domain.conversation.guards.result import (
    AskFor,
    Confirm,
    GuardResult,
    OverCap,
    Pass,
    Refuse,
)
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import Origin, PendingEntry
from bakikhata.domain.conversation.replies import (
    ask,
    customer_name,
    no_dues,
    read_back,
    refused_blocked,
    refused_over_cap,
    refused_over_limit,
    settle_read_back,
)
from bakikhata.domain.customers.customer import Customer
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import OverLimit
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka

_INTENT = {EntryKind.CREDIT: Intent.ADD_CREDIT, EntryKind.PAYMENT: Intent.ADD_PAYMENT}


@dataclass(frozen=True, slots=True)
class _Ready:
    pending: PendingEntry
    customer: Customer
    kind: EntryKind
    amount: Taka
    outstanding: Taka
    settle: bool


@dataclass(frozen=True, slots=True)
class _NoDues:
    customer: Customer


def judge(request: Request, pending: PendingEntry, used: int) -> Reply:
    ready = _ready(request, pending)
    if isinstance(ready, AskFor):
        return ask_reply(request, pending, ready, used)
    if isinstance(ready, _NoDues):
        name = _name(request, ready.customer)
        label = Label(pending.intent, ready.customer.id)
        return Reply(Behaviour.DO, no_dues(name), Session(), label, _why(pending, ()))
    results = _results(request, pending, ready)
    refusal = decide(results)
    if isinstance(refusal, Refuse):
        return _refused(request, ready, refusal, results)
    return _read_back(request, ready, results, used)


def recheck_entry(request: Request, draft: Draft, used: int) -> Reply:
    """Judge a draft again after "না, ৬০০". `used` is the state's counter; the change spends one."""
    proposal = draft.proposal
    if not isinstance(proposal, NewEntry):
        raise ValueError("only a new entry can have its amount changed")
    origin = Origin(draft.raw_input, draft.source, draft.created_at, draft.confidence, draft.tier)
    past = mentions_past(normalize(draft.raw_input))
    pending = PendingEntry(
        _INTENT[proposal.kind], proposal.customer, proposal.kind, proposal.amount, origin,
        past_date=past,
    )  # fmt: skip
    return judge(request, pending, used + 1)


def _ready(request: Request, pending: PendingEntry) -> _Ready | _NoDues | AskFor:
    missing = check_required(pending)
    if isinstance(missing, AskFor):
        return missing
    if pending.customer is None or pending.kind is None:
        return AskFor(AskField.INTENT)
    customer = request.book.get(pending.customer)
    outstanding = request.khata.outstanding(customer.id)
    if not pending.settle_in_full and pending.amount is not None:
        return _Ready(pending, customer, pending.kind, pending.amount, outstanding, False)
    if outstanding.value <= 0:
        return _NoDues(customer)
    return _Ready(pending, customer, pending.kind, outstanding, outstanding, True)


def _results(request: Request, pending: PendingEntry, ready: _Ready) -> list[GuardResult]:
    entry = NewEntry(ready.customer.id, ready.kind, ready.amount)
    check = EntryCheck(
        entry, ready.customer.category, ready.outstanding, request.khata, request.now
    )
    settings = request.shop.settings
    skipped: list[GuardResult] = [
        Pass(),
        Pass(),
    ]  # a settle is the balance, not a slip of the tongue
    cap, over = (
        skipped
        if ready.settle
        else (check_cap(check, settings), check_overpayment(check, settings))
    )
    date = Confirm(AskField.CONFIRM_DATE) if pending.past_date else Pass()
    return [cap, check_limit(check, settings), date, check_duplicate(check, settings), over]


def _refused(
    request: Request, ready: _Ready, refusal: Refuse, results: Sequence[GuardResult]
) -> Reply:
    text = _refusal_text(_name(request, ready.customer), refusal)
    label = Label(ready.pending.intent, ready.customer.id, ready.amount)
    return Reply(Behaviour.REFUSE, text, Session(), label, _why(ready.pending, results))


def _refusal_text(name: str, refusal: Refuse) -> str:
    reason = refusal.reason
    if isinstance(reason, OverCap):
        return refused_over_cap(reason.amount, reason.cap)
    if isinstance(reason, OverLimit):
        return refused_over_limit(name, reason.limit, reason.outstanding, reason.requested)
    return refused_blocked(name)  # the only other reason is Blocked


def _read_back(request: Request, ready: _Ready, results: Sequence[GuardResult], used: int) -> Reply:
    warnings = confirmations(results)
    text = " ".join([*(ask(field) for field in warnings), _preview(request, ready)])
    draft = ready.pending.origin.draft(
        draft_id(request), NewEntry(ready.customer.id, ready.kind, ready.amount)
    )
    first = warnings[0] if warnings else None
    label = Label(ready.pending.intent, ready.customer.id, ready.amount, first)
    behaviour = Behaviour.ASK if warnings else Behaviour.DO
    session = awaiting_yes(request, draft, text, used)
    return Reply(behaviour, text, session, label, _why(ready.pending, results))


def _preview(request: Request, ready: _Ready) -> str:
    name = _name(request, ready.customer)
    if ready.settle or _states_full_balance(ready):
        return settle_read_back(name, ready.amount)
    after = ready.outstanding + ready.amount
    if ready.kind is EntryKind.PAYMENT:
        after = ready.outstanding - ready.amount
    return read_back(name, ready.kind, ready.amount, ready.outstanding, after)


def _states_full_balance(ready: _Ready) -> bool:
    return (
        ready.kind is EntryKind.PAYMENT
        and ready.outstanding.value > 0
        and ready.amount == ready.outstanding
    )


def _name(request: Request, customer: Customer) -> str:
    return customer_name(customer, request.book)


def _why(pending: PendingEntry, results: Sequence[GuardResult]) -> Why:
    fired = tuple(describe(r) for r in results if not isinstance(r, Pass))
    return Why(tier=pending.origin.tier, guards=fired)

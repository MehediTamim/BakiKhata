"""Stage A for a credit or a payment: read the sentence into a pending entry, ask for what is
missing, and hand a complete entry to the judge. Code reads the numbers; the model only proposes."""

from collections.abc import Sequence
from dataclasses import replace
from typing import Literal

from bakikhata.application.asking import ask_reply
from bakikhata.application.judge_entry import judge
from bakikhata.application.session import Reply, Request, Why, origin_of
from bakikhata.domain.conversation.behaviour import decide, describe
from bakikhata.domain.conversation.customer_pick import (
    RECENT_CHATS,
    CustomerPick,
    NewName,
    PickContext,
    Picked,
    last_customer,
    pick_customer,
    recent_customers,
)
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.direction_agreement import check_direction, entry_kind
from bakikhata.domain.conversation.guards.future_tense import check_future
from bakikhata.domain.conversation.guards.past_date import check_past_date
from bakikhata.domain.conversation.guards.per_unit import check_per_unit
from bakikhata.domain.conversation.guards.required_fields import check_required
from bakikhata.domain.conversation.guards.result import AskFor, Confirm, GuardResult, Pass
from bakikhata.domain.conversation.guards.two_amounts import check_two_amounts
from bakikhata.domain.conversation.intent import IntentProposal
from bakikhata.domain.conversation.pending import PendingEntry
from bakikhata.domain.conversation.reading import Reading, read
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.language.amounts import NoAmount, One, Several, WholeBalance


def propose_entry(request: Request, reading: Reading, proposal: IntentProposal) -> Reply:
    ttl_s = request.shop.settings.context_ttl_s
    context = PickContext(
        request.book,
        last_customer(request.khata),
        request.now,
        ttl_s,
        recent_customers(request.khata, RECENT_CHATS),
    )
    pick = pick_customer(reading.text, proposal.customer_text, context, offer_new=True)
    pending = _pending(request, reading, proposal, pick)
    results = [check_future(reading), _pick_result(pick), *_sentence(reading, pending)]
    asked = decide(results)
    reply = (
        ask_reply(request, pending, asked, 0)
        if isinstance(asked, AskFor)
        else judge(request, pending, 0)
    )
    source = pick.source if isinstance(pick, Picked) else None
    return _with_reading(_traced(reply, proposal, results, source), reading)


def continue_entry(request: Request, pending: PendingEntry, used: int) -> Reply:
    """After a field was filled: the sentence checks run again on the original sentence
    (an answer fills one field, it does not change the sentence), then the missing ones."""
    reading = read(pending.origin.raw_input, pending.intent)
    asked = decide(_sentence(reading, pending))
    if isinstance(asked, AskFor):
        return ask_reply(request, pending, asked, used)
    return judge(request, pending, used)


def _sentence(reading: Reading, pending: PendingEntry) -> list[GuardResult]:
    """Direction, two amounts, per unit, then the missing fields; an answered ask is skipped."""
    checks = [check_direction(reading), check_two_amounts(reading), check_per_unit(reading)]
    kept = [r for r in checks if not (isinstance(r, AskFor) and r.field in pending.answered)]
    return [*kept, *_missing(pending)]


def _pending(
    request: Request, reading: Reading, proposal: IntentProposal, pick: CustomerPick
) -> PendingEntry:
    amount = reading.amount
    return PendingEntry(
        intent=proposal.intent,
        customer=pick.customer.id if isinstance(pick, Picked) else None,
        kind=entry_kind(reading),
        amount=amount.amount if isinstance(amount, One) else None,
        origin=origin_of(request, proposal.tier),
        settle_in_full=isinstance(amount, WholeBalance),
        past_date=isinstance(check_past_date(reading), Confirm),
        new_name=pick.name if isinstance(pick, NewName) else None,
    )


def _pick_result(pick: CustomerPick) -> GuardResult:
    if isinstance(pick, NewName):
        return AskFor(AskField.NEW_CUSTOMER)
    return pick if isinstance(pick, AskFor) else Pass()


def _missing(pending: PendingEntry) -> list[GuardResult]:
    """A settle in full needs a payment: "write the whole balance as credit" has no amount."""
    settle_credit = pending.settle_in_full and pending.kind is EntryKind.CREDIT
    return [AskFor(AskField.AMOUNT) if settle_credit else Pass(), check_required(pending)]


def _traced(
    reply: Reply,
    proposal: IntentProposal,
    results: Sequence[GuardResult],
    source: Literal["said", "context"] | None,
) -> Reply:
    fired = tuple(describe(r) for r in results if not isinstance(r, Pass))
    why = Why(proposal.tier, (*fired, *reply.why.guards), source, None)
    return replace(reply, why=why)


_AMOUNT_KINDS = {One: "one", NoAmount: "none", Several: "several", WholeBalance: "whole_balance"}


def _with_reading(reply: Reply, reading: Reading) -> Reply:
    """What the code lexicons read, as words: never the amount itself."""
    found = reading.direction.direction
    kind = _AMOUNT_KINDS.get(type(reading.amount), "unclear")
    why = replace(reply.why, direction=found.value if found else "none", amount_kind=kind)
    return replace(reply, why=why)

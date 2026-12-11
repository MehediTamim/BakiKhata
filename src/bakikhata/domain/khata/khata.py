"""The Khata aggregate: an immutable, append-only tuple of chained lines.
record() takes only a ConfirmedDraft and returns a new Khata plus the lines it appended."""

from dataclasses import dataclass, replace
from datetime import datetime, tzinfo
from typing import Self

from bakikhata.domain.conversation.draft import (
    ConfirmedDraft,
    Correction,
    NewCustomer,
    NewEntry,
    Undo,
)
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata import queries
from bakikhata.domain.khata.chain import first_broken, tail_hash
from bakikhata.domain.khata.entry import CustomerAdded, Entry, EntryId, EntryKind, Line
from bakikhata.domain.money import Taka

_NO_ID = EntryId("")


@dataclass(frozen=True, slots=True)
class Khata:
    lines: tuple[Line, ...] = ()

    @classmethod
    def empty(cls) -> Self:
        return cls()

    def record(self, confirmed: ConfirmedDraft, tz: tzinfo) -> tuple[Self, tuple[Line, ...]]:
        """Append the confirmed proposal; a draft id already written appends nothing.

        "Today" for an undo or correction target is confirmed_at's calendar day in tz, so a
        UTC-stamped confirmation still uses the Dhaka day. Raises ValueError for a programming
        error: a naive time, an impossible amount, or a target not open today.
        """
        if any(line.draft_id == confirmed.draft.id for line in self.lines):
            return self, ()
        self._refuse_known_customer(confirmed)
        lines = self.lines
        for template in _templates(self.lines, confirmed, tz):
            lines = (*lines, _seal(template, lines))
        return replace(self, lines=lines), lines[len(self.lines) :]

    def _refuse_known_customer(self, confirmed: ConfirmedDraft) -> None:
        proposal = confirmed.draft.proposal
        if isinstance(proposal, NewCustomer) and any(
            added.customer == proposal.customer_id for added in self.customers_added()
        ):
            raise ValueError(f"customer {proposal.customer_id} is already added")

    def outstanding(self, customer: CustomerId) -> Taka:
        return queries.outstanding(self.lines, customer)

    def last_unreversed_today(self, now: datetime, tz: tzinfo) -> Entry | None:
        open_entries = queries.open_today(self.lines, now, tz)
        return open_entries[-1] if open_entries else None

    def today_entries_for(
        self, customer: CustomerId, amount: Taka, now: datetime, tz: tzinfo
    ) -> tuple[Entry, ...]:
        """Today's unreversed entries for this customer and amount: what a correction may name."""
        return tuple(
            entry
            for entry in queries.open_today(self.lines, now, tz)
            if entry.customer == customer and entry.amount == amount
        )

    def entries_today(self, now: datetime, tz: tzinfo) -> tuple[Entry, ...]:
        return queries.entries_today(self.lines, now, tz)

    def verify_chain(self) -> int | None:
        return first_broken(self.lines)

    def customers_added(self) -> tuple[CustomerAdded, ...]:
        return queries.customers_added(self.lines)


def _templates(lines: tuple[Line, ...], confirmed: ConfirmedDraft, tz: tzinfo) -> tuple[Line, ...]:
    """The lines to append, still without id and prev_hash."""
    at = confirmed.confirmed_at
    if at.utcoffset() is None:
        raise ValueError("confirmed_at needs a timezone")
    match confirmed.draft.proposal:
        case NewEntry(customer, kind, amount):
            return (_money_line(confirmed, customer, kind, amount),)
        case Undo(target_id):
            return (_reversal(confirmed, _target(lines, target_id, at, tz)),)
        case Correction(target_id, new_amount):
            target = _target(lines, target_id, at, tz)
            fixed = _money_line(confirmed, target.customer, target.kind, new_amount)
            return (_reversal(confirmed, target), fixed)
        case NewCustomer(customer_id, name, category):
            draft_id = confirmed.draft.id
            return (CustomerAdded(_NO_ID, at, customer_id, name.value, category, draft_id, ""),)


def _money_line(
    confirmed: ConfirmedDraft, customer: CustomerId, kind: EntryKind, amount: Taka
) -> Entry:
    if kind is EntryKind.REVERSAL or amount.value <= 0:
        raise ValueError(f"a new entry needs a positive credit or payment, got {kind} {amount}")
    draft = confirmed.draft
    return Entry(
        id=_NO_ID,
        at=confirmed.confirmed_at,
        customer=customer,
        kind=kind,
        amount=amount,
        draft_id=draft.id,
        raw_input=draft.raw_input,
        source=draft.source,
        reverses=None,
        confidence=draft.confidence,
        tier=draft.tier,
        prev_hash="",
    )


def _reversal(confirmed: ConfirmedDraft, target: Entry) -> Entry:
    # Built directly, not via _money_line: a reversal copies the target and is never refused.
    return replace(
        target,
        id=_NO_ID,
        at=confirmed.confirmed_at,
        kind=EntryKind.REVERSAL,
        draft_id=confirmed.draft.id,
        raw_input=confirmed.draft.raw_input,
        source=confirmed.draft.source,
        reverses=target.id,
        confidence=confirmed.draft.confidence,
        tier=confirmed.draft.tier,
    )


def _target(lines: tuple[Line, ...], target_id: EntryId, at: datetime, tz: tzinfo) -> Entry:
    for entry in queries.open_today(lines, at, tz):
        if entry.id == target_id:
            return entry
    raise ValueError(f"cannot reverse {target_id}: not an unreversed entry from today")


def _seal(template: Line, lines: tuple[Line, ...]) -> Line:
    """Give the line its sequential id and the hash of the line before it."""
    return replace(template, id=EntryId(f"e{len(lines) + 1:06d}"), prev_hash=tail_hash(lines))

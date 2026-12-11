"""Stateful property test: the khata against a plain list kept by the machine.
Checks replayed balances, an untouched prefix, a valid chain and draft-id idempotency."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from bakikhata.domain.conversation.draft import (
    ConfirmedDraft,
    Correction,
    Draft,
    NewEntry,
    Proposal,
    Undo,
)
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import Entry, EntryId, EntryKind
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.money import Taka

DHAKA = timezone(timedelta(hours=6))
START = datetime(2026, 12, 11, 9, 0, tzinfo=DHAKA)
CUSTOMERS = [CustomerId("c01"), CustomerId("c02"), CustomerId("c03")]
AMOUNTS = st.integers(min_value=1, max_value=20_000)


@dataclass
class ModelEntry:
    id: EntryId
    customer: CustomerId
    signed: int
    reversed: bool = False


class KhataMachine(RuleBasedStateMachine):
    def __init__(self) -> None:
        super().__init__()
        self.khata = Khata.empty()
        self.model: list[ModelEntry] = []
        self.confirmed: list[ConfirmedDraft] = []
        self.seen_lines = self.khata.lines

    def _record(self, proposal: Proposal) -> tuple[Entry, ...]:
        at = START + timedelta(seconds=len(self.confirmed))
        draft = Draft(f"d{len(self.confirmed)}", proposal, "raw", "text", at)
        confirmed = ConfirmedDraft(draft, at)
        self.khata, lines = self.khata.record(confirmed, DHAKA)
        self.confirmed.append(confirmed)
        return tuple(line for line in lines if isinstance(line, Entry))

    def _add(self, entry: Entry) -> None:
        sign = 1 if entry.kind is EntryKind.CREDIT else -1
        self.model.append(ModelEntry(entry.id, entry.customer, sign * entry.amount.value))

    def _model_target(self) -> ModelEntry | None:
        return next((m for m in reversed(self.model) if not m.reversed), None)

    @rule(customer=st.sampled_from(CUSTOMERS), amount=AMOUNTS)
    def credit(self, customer: CustomerId, amount: int) -> None:
        (entry,) = self._record(NewEntry(customer, EntryKind.CREDIT, Taka(amount)))
        self._add(entry)

    @rule(customer=st.sampled_from(CUSTOMERS), amount=AMOUNTS)
    def payment(self, customer: CustomerId, amount: int) -> None:
        (entry,) = self._record(NewEntry(customer, EntryKind.PAYMENT, Taka(amount)))
        self._add(entry)

    @rule()
    def undo(self) -> None:
        target = self._model_target()
        found = self.khata.last_unreversed_today(START, DHAKA)
        assert (found.id if found else None) == (target.id if target else None)
        if target is None:
            return
        self._record(Undo(target.id))
        target.reversed = True

    @rule(amount=AMOUNTS)
    def correct(self, amount: int) -> None:
        target = self._model_target()
        if target is None:
            return
        _, fixed = self._record(Correction(target.id, Taka(amount)))
        target.reversed = True
        self._add(fixed)

    @rule(data=st.data())
    def confirm_again(self, data: st.DataObject) -> None:
        if not self.confirmed:
            return
        again = data.draw(st.sampled_from(self.confirmed))
        before = self.khata
        self.khata, lines = self.khata.record(again, DHAKA)
        assert lines == ()
        assert self.khata == before

    @invariant()
    def outstanding_matches_a_plain_fold(self) -> None:
        for customer in CUSTOMERS:
            live = (m for m in self.model if m.customer == customer and not m.reversed)
            expected = sum(m.signed for m in live)
            assert self.khata.outstanding(customer) == Taka(expected)

    @invariant()
    def earlier_lines_never_change(self) -> None:
        assert self.khata.lines[: len(self.seen_lines)] == self.seen_lines
        self.seen_lines = self.khata.lines

    @invariant()
    def chain_verifies(self) -> None:
        assert self.khata.verify_chain() is None


KhataMachine.TestCase.settings = settings(max_examples=50, stateful_step_count=20, deadline=None)
TestKhataMachine = KhataMachine.TestCase

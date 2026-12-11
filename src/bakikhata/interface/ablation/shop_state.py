"""The case's shop: roster conversion, balances seeded as lines, and a clock for replay.
The app has no opening balances, so each becomes a line minted through the real yes."""

from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo

from eval.schema import Customer as CaseCustomer
from eval.schema import Seed

from bakikhata.application.ports import KhataStore
from bakikhata.domain.conversation.dialogue import answer
from bakikhata.domain.conversation.dialogue_states import AwaitingYesNo, Confirmed, DialogueClock
from bakikhata.domain.conversation.draft import ConfirmedDraft, Draft, NewEntry
from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import Settings

_YES = "হ্যাঁ"


class ReplayClock:
    """Moves only by `advance`, as the case's `after_s` values assume."""

    def __init__(self, start: datetime) -> None:
        if start.utcoffset() is None:
            raise ValueError("ReplayClock needs an aware datetime")
        self._at = start

    def now(self) -> datetime:
        return self._at

    def advance(self, seconds: float) -> None:
        self._at += timedelta(seconds=seconds)


def to_customer(c: CaseCustomer) -> Customer:
    extra = (c.nickname_latin,) if c.nickname_latin else ()
    return Customer(
        CustomerId(c.id), Name(c.name_bn), (c.name_latin, *extra), c.nickname_bn, c.phone,
        Category(c.category),
    )  # fmt: skip


@dataclass(frozen=True, slots=True)
class SeedPlan:
    roster: tuple[CaseCustomer, ...]
    seed: Seed
    now: datetime
    tz: tzinfo


@dataclass(frozen=True, slots=True)
class _Planned:
    customer: str
    kind: EntryKind
    amount: int
    at: datetime


def _planned(plan: SeedPlan) -> list[_Planned]:
    overrides = plan.seed.balances or {}
    yesterday = plan.now - timedelta(days=1)
    items: list[_Planned] = []
    for c in sorted(plan.roster, key=lambda c: c.id):
        balance = overrides.get(c.id, c.opening_balance)
        if balance:
            kind = EntryKind.CREDIT if balance > 0 else EntryKind.PAYMENT
            items.append(_Planned(c.id, kind, abs(balance), yesterday))
    today = sorted(plan.seed.today, key=lambda e: -e.ago_s)
    for e in today:
        kind = EntryKind.CREDIT if e.kind == "credit" else EntryKind.PAYMENT
        items.append(_Planned(e.customer, kind, e.amount, plan.now - timedelta(seconds=e.ago_s)))
    return items


def seed_khata(store: KhataStore, plan: SeedPlan, settings: Settings) -> None:
    khata = store.load().khata
    for n, item in enumerate(_planned(plan), start=1):
        khata, lines = khata.record(_mint(item, f"seed-{n}", settings), plan.tz)
        store.append(lines)


def _mint(item: _Planned, draft_id: str, settings: Settings) -> ConfirmedDraft:
    """The only legal way to a ConfirmedDraft: a read-back state and a yes."""
    entry = NewEntry(CustomerId(item.customer), item.kind, Taka(item.amount))
    draft = Draft(draft_id, entry, "seed", "text", item.at)
    clock = DialogueClock(item.at, settings.draft_ttl_s)
    heard = answer(AwaitingYesNo(draft, item.at, 0), _YES, clock)
    if not isinstance(heard, Confirmed):
        raise RuntimeError(f"seed line {draft_id} was not confirmed")
    return heard.confirmed

"""Demo data for `bakikhata seed-demo`: a few shop customers with credits and payments.

Every line goes through Khata.record with a ConfirmedDraft minted by the dialogue's own yes,
so the chain, the credit policy's inputs and the append-only rule are the app's own."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final
from zoneinfo import ZoneInfo

from bakikhata.application.ports import KhataStore
from bakikhata.domain.conversation.dialogue import answer
from bakikhata.domain.conversation.dialogue_states import AwaitingYesNo, Confirmed, DialogueClock
from bakikhata.domain.conversation.draft import ConfirmedDraft, Draft, NewEntry
from bakikhata.domain.customers.customer import Customer, CustomerId
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import Settings

_YES: Final = "হ্যাঁ"
CREDIT, PAYMENT = EntryKind.CREDIT, EntryKind.PAYMENT


@dataclass(frozen=True, slots=True)
class DemoRow:
    customer: str  # a roster id
    kind: EntryKind
    amount: int
    days_ago: int


# Sumon (c05, a new customer) stays empty so the demo can show a limit refusal.
DEMO_ROWS: Final = (
    DemoRow("c01", CREDIT, 800, 3),  # Karim
    DemoRow("c02", CREDIT, 1500, 3),  # Boro Rahim
    DemoRow("c04", CREDIT, 1100, 2),  # Fatema
    DemoRow("c06", CREDIT, 2000, 2),  # Nasir
    DemoRow("c03", CREDIT, 300, 2),  # Choto Rahim, a new customer
    DemoRow("c01", PAYMENT, 300, 1),
    DemoRow("c04", PAYMENT, 500, 1),
    DemoRow("c02", PAYMENT, 700, 1),
)


def seed_demo(
    store: KhataStore,
    roster: tuple[Customer, ...],
    now: datetime,
    settings: Settings,
) -> int:
    """Raises ValueError for a khata that already has lines or a roster without a demo id."""
    tz = ZoneInfo(settings.timezone)
    khata = store.load().khata
    if khata.lines:
        raise ValueError("khata is not empty; seed-demo only fills a new khata")
    known = {str(c.id) for c in roster}
    missing = sorted({row.customer for row in DEMO_ROWS} - known)
    if missing:
        raise ValueError(f"roster has no customer {', '.join(missing)}")
    for n, row in enumerate(DEMO_ROWS, start=1):
        at = now - timedelta(days=row.days_ago) + timedelta(minutes=n)
        khata, lines = khata.record(_mint(row, f"demo-{n}", at, settings), tz)
        store.append(lines)
    return len(khata.lines)


def _mint(row: DemoRow, draft_id: str, at: datetime, settings: Settings) -> ConfirmedDraft:
    entry = NewEntry(CustomerId(row.customer), row.kind, Taka(row.amount))
    draft = Draft(draft_id, entry, "demo seed", "text", at)
    heard = answer(AwaitingYesNo(draft, at, 0), _YES, DialogueClock(at, settings.draft_ttl_s))
    if not isinstance(heard, Confirmed):
        raise RuntimeError(f"demo line {draft_id} was not confirmed")
    return heard.confirmed

"""A small shop for application tests: a roster shaped like eval/cases/shop.json and make_shop.
`seeded` writes entries through Khata.record so balances are replayed, never typed in."""

from datetime import datetime, timedelta, timezone
from threading import Lock

from bakikhata.application.ports import IntentModel, KhataStore
from bakikhata.application.session import Shop
from bakikhata.domain.conversation.draft import ConfirmedDraft, Draft, NewEntry
from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import Settings
from tests.fakes.clock import FixedClock
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import FakeIntentModel

DHAKA = timezone(timedelta(hours=6))
NOON = datetime(2026, 12, 11, 12, 0, tzinfo=DHAKA)
KARIM, BORO_RAHIM, CHOTO_RAHIM, FATEMA = (CustomerId(f"c0{n}") for n in (1, 2, 3, 4))
CREDIT, PAYMENT = EntryKind.CREDIT, EntryKind.PAYMENT


def _customer(number: int, name: str, category: Category, nickname: str | None = None) -> Customer:
    return Customer(CustomerId(f"c{number:02d}"), Name(name), (), nickname, None, category)


ROSTER = (
    _customer(1, "করিম", Category.REGULAR),
    _customer(2, "রহিম", Category.REGULAR, "বড় রহিম"),
    _customer(3, "রহিম", Category.NEW, "ছোট রহিম"),
    _customer(4, "ফাতেমা", Category.REGULAR),
    _customer(5, "বাবুল", Category.BLOCKED),
    _customer(6, "জোবেদা", Category.NEW),
)


def make_shop(
    model: IntentModel | None = None,
    store: KhataStore | None = None,
    at: datetime = NOON,
    clock: FixedClock | None = None,
) -> Shop:
    return Shop(
        store=store if store is not None else InMemoryKhata(),
        clock=clock if clock is not None else FixedClock(at),
        model=model if model is not None else FakeIntentModel(),
        settings=Settings(),
        tz=DHAKA,
        roster=ROSTER,
        write_lock=Lock(),
    )


Row = tuple[CustomerId, EntryKind, int, datetime]


def confirmed_entry(draft_id: str, row: Row) -> ConfirmedDraft:
    customer, kind, amount, at = row
    draft = Draft(draft_id, NewEntry(customer, kind, Taka(amount)), "test", "text", at)
    return ConfirmedDraft(draft, at)


def seeded(store: KhataStore, *rows: Row) -> Khata:
    """Write each row through Khata.record and append; returns the khata as stored."""
    khata = store.load().khata
    for row in rows:
        khata, lines = khata.record(confirmed_entry(f"seed-{len(khata.lines)}", row), DHAKA)
        store.append(lines)
    return khata

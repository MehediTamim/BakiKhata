"""Open the khata once at boot: refuse a damaged file, keep the torn-tail notice for the page.
The store reports a torn tail only on the load that moves it aside, so it is captured here."""

from dataclasses import dataclass

from bakikhata.application.ports import KhataStore
from bakikhata.domain.conversation.replies_changes import TORN_NOTICE
from bakikhata.domain.customers.customer import Customer
from bakikhata.domain.customers.roster import shop_book


@dataclass(frozen=True, slots=True)
class StartupReport:
    notice: str | None
    last_line_id: str | None


def open_khata(store: KhataStore, roster: tuple[Customer, ...]) -> StartupReport:
    """Raises KhataCorrupted and KhataReadFailed from the store; ValueError when an added
    customer id clashes with the roster."""
    loaded = store.load()
    shop_book(roster, loaded.khata.customers_added())
    if loaded.torn_tail_bytes == 0:
        return StartupReport(None, None)
    lines = loaded.khata.lines
    return StartupReport(TORN_NOTICE, lines[-1].id if lines else None)

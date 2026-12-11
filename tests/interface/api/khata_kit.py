"""Shared builders for the khata and customers route tests: lines written through Khata.record."""

from bakikhata.application.ports import KhataStore
from bakikhata.domain.conversation.draft import ConfirmedDraft, Draft, NewCustomer, Undo
from bakikhata.domain.customers.customer import CustomerId, Name
from bakikhata.domain.khata.entry import EntryId
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.settings import Settings
from tests.application.shop_fixtures import (
    BORO_RAHIM,
    DHAKA,
    KARIM,
    NOON,
    ROSTER,
    seeded,
)

__all__ = ["BORO_RAHIM", "KARIM", "ROSTER", "SETTINGS", "add_customer", "reverse", "seeded"]

SETTINGS = Settings()


def _write(store: KhataStore, confirmed: ConfirmedDraft) -> None:
    _, lines = store.load().khata.record(confirmed, DHAKA)
    store.append(lines)


def reverse(store: KhataStore, target: EntryId, draft_id: str = "undo-1") -> None:
    draft = Draft(draft_id, Undo(target), "test", "text", NOON)
    _write(store, ConfirmedDraft(draft, NOON))


def add_customer(store: KhataStore, customer: str, name: str, category: Category) -> None:
    proposal = NewCustomer(CustomerId(customer), Name(name), category)
    _write(store, ConfirmedDraft(Draft("new-1", proposal, "test", "text", NOON), NOON))

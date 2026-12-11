"""Small builders shared by the dialogue tests: one pending credit draft, a Dhaka clock, customers.
The draft is asked at Dhaka noon; `at(s)` answers s seconds later under a 120 s TTL."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone

from bakikhata.domain.conversation.dialogue import AwaitingYesNo, DialogueClock
from bakikhata.domain.conversation.draft import Draft, NewEntry, Undo
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import Origin, PendingCustomer, PendingEntry
from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.khata.entry import EntryId, EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka

DHAKA = timezone(timedelta(hours=6))
ASKED = datetime(2026, 12, 11, 12, 0, tzinfo=DHAKA)
TTL_S = 120
ENTRY = NewEntry(CustomerId("c1"), EntryKind.CREDIT, Taka(500))
DRAFT = Draft("d1", ENTRY, "করিমের ৫০০ বাকি", "voice", ASKED)
UNDO = Draft("d2", Undo(EntryId("e000001")), "ভুল হয়েছে", "text", ASKED)
WAITING = AwaitingYesNo(DRAFT, ASKED, 0)
ORIGIN = Origin("করিমের বাকি", "voice", ASKED, None, None)
PENDING = PendingEntry(Intent.ADD_CREDIT, CustomerId("c1"), EntryKind.CREDIT, None, ORIGIN)
NO_CUSTOMER = PendingEntry(Intent.ADD_CREDIT, None, EntryKind.CREDIT, Taka(500), ORIGIN)
NO_DIRECTION = PendingEntry(Intent.ADD_CREDIT, CustomerId("c1"), None, Taka(500), ORIGIN)
NEW_PERSON = PendingCustomer(None, None, ORIGIN)


def _customer(cid: str, name: str, nickname: str | None = None) -> Customer:
    return Customer(CustomerId(cid), Name(name), (), nickname, None, Category.REGULAR)


KARIM = _customer("c1", "করিম")
BORO = _customer("c2", "রহিম", "বড় রহিম")
CHOTO = _customer("c3", "রহিম", "ছোট রহিম")


def at(seconds: int) -> DialogueClock:
    return DialogueClock(ASKED + timedelta(seconds=seconds), TTL_S)


def with_amount(draft: Draft, amount: int) -> Draft:
    return replace(draft, proposal=replace(ENTRY, amount=Taka(amount)))


def with_customer(draft: Draft, customer: Customer) -> Draft:
    return replace(draft, proposal=replace(ENTRY, customer=customer.id))


def pending_with(pending: PendingEntry, **changes: object) -> PendingEntry:
    return replace(pending, **changes)  # type: ignore[arg-type]

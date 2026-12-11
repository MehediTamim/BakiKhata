"""Small builders shared by the khata tests: fixed customers, a Dhaka noon, and confirm/put.
Tests may build a ConfirmedDraft directly; only src code is limited to dialogue.py."""

from datetime import datetime, timedelta, timezone

from bakikhata.domain.conversation.draft import ConfirmedDraft, Draft, NewEntry, Proposal
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import Entry, EntryKind, Line, Tier
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.money import Taka

DHAKA = timezone(timedelta(hours=6))
NOON = datetime(2026, 12, 11, 12, 0, tzinfo=DHAKA)
KARIM = CustomerId("c01")
RAHIM = CustomerId("c02")
CREDIT, PAYMENT, REVERSAL = EntryKind.CREDIT, EntryKind.PAYMENT, EntryKind.REVERSAL


def confirm(proposal: Proposal, at: datetime, draft_id: str) -> ConfirmedDraft:
    draft = Draft(draft_id, proposal, "করিমের ৫০০ বাকি", "voice", at, 0.9, Tier.LLM)
    return ConfirmedDraft(draft, at)


def put(khata: Khata, proposal: Proposal, at: datetime = NOON) -> tuple[Khata, Entry]:
    """Record one proposal under a fresh draft id (Dhaka day) and return its last line."""
    khata, lines = khata.record(confirm(proposal, at, f"d{len(khata.lines) + 1}"), DHAKA)
    last = lines[-1]
    assert isinstance(last, Entry)
    return khata, last


def credit(khata: Khata, draft_id: str = "d1", amount: int = 500) -> tuple[Khata, tuple[Line, ...]]:
    """Record one KARIM credit under the given draft id; returns the new khata and its lines."""
    proposal = NewEntry(KARIM, CREDIT, Taka(amount))
    return khata.record(confirm(proposal, NOON, draft_id), DHAKA)

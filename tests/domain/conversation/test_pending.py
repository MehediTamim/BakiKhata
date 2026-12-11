"""Tests for pending entries: the origin builds a draft, and follow-ups are counted per field."""

import pytest

from bakikhata.domain.conversation.draft import AskField, NewEntry
from bakikhata.domain.conversation.pending import Origin, may_ask, spend
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import EntryKind, Tier
from bakikhata.domain.money import Taka
from tests.domain.conversation.dialogue_builders import ASKED, ORIGIN


def test_origin_builds_a_draft_with_its_metadata() -> None:
    origin = Origin("করিমের ৫০০ বাকি", "voice", ASKED, 0.8, Tier.RULES)
    entry = NewEntry(CustomerId("c1"), EntryKind.CREDIT, Taka(500))
    draft = origin.draft("d9", entry)
    assert (draft.id, draft.proposal, draft.raw_input, draft.source) == (
        "d9", entry, "করিমের ৫০০ বাকি", "voice",
    )  # fmt: skip
    assert (draft.created_at, draft.confidence, draft.tier) == (ASKED, 0.8, Tier.RULES)
    assert ORIGIN.draft("d1", entry).confidence is None


@pytest.mark.parametrize(
    ("field", "used", "allowed", "after"),
    [
        (AskField.AMOUNT, 0, True, 1),
        (AskField.AMOUNT, 1, False, 2),
        (AskField.NEW_CUSTOMER, 1, True, 1),
        (AskField.CATEGORY, 1, True, 1),
    ],
)
def test_may_ask_and_spend(field: AskField, used: int, allowed: bool, after: int) -> None:
    assert may_ask(field, used, 1) is allowed
    assert spend(field, used) == after

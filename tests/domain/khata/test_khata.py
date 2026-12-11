"""The Khata aggregate: balances, line metadata, idempotent drafts and the chain.
Undo and correction live in test_khata_reversals.py."""

import dataclasses
from datetime import datetime

import pytest

from bakikhata.domain.conversation.draft import NewCustomer, NewEntry
from bakikhata.domain.customers.customer import Name
from bakikhata.domain.khata.chain import GENESIS, canonical, link
from bakikhata.domain.khata.entry import CustomerAdded, Entry, EntryId, Tier
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from tests.domain.khata.builders import (
    CREDIT,
    DHAKA,
    KARIM,
    NOON,
    PAYMENT,
    RAHIM,
    REVERSAL,
    confirm,
    put,
)


def test_credit_then_payment_outstanding() -> None:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    khata, _ = put(khata, NewEntry(KARIM, PAYMENT, Taka(200)))
    assert khata.outstanding(KARIM) == Taka(300)
    assert khata.outstanding(RAHIM) == Taka(0)


def test_payment_beyond_balance_is_an_advance() -> None:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(300)))
    khata, _ = put(khata, NewEntry(KARIM, PAYMENT, Taka(500)))
    assert khata.outstanding(KARIM) == Taka(-200)


def test_entry_carries_the_draft_and_a_sequential_id() -> None:
    khata, first = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    _, second = put(khata, NewEntry(RAHIM, CREDIT, Taka(300)))
    assert (first.id, second.id) == ("e000001", "e000002")
    assert (first.at, first.draft_id, first.source) == (NOON, "d1", "voice")
    assert (first.confidence, first.tier, first.reverses) == (0.9, Tier.LLM, None)


def test_same_draft_id_twice_appends_once() -> None:
    confirmed = confirm(NewEntry(KARIM, CREDIT, Taka(500)), NOON, "d-same")
    once, appended = Khata.empty().record(confirmed, DHAKA)
    twice, again = once.record(confirmed, DHAKA)
    assert len(appended) == 1
    assert again == ()
    assert twice == once
    assert twice.outstanding(KARIM) == Taka(500)


def test_customer_added_line_is_chained() -> None:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    new = confirm(NewCustomer(RAHIM, Name("রহিম"), Category.NEW), NOON, "d-new")
    khata, lines = khata.record(new, DHAKA)
    (added,) = lines
    assert isinstance(added, CustomerAdded)
    assert (added.customer, added.name, added.category) == (RAHIM, "রহিম", Category.NEW)
    assert khata.customers_added() == (added,)
    first = khata.lines[0]
    assert first.prev_hash == GENESIS
    assert added.prev_hash == link(first.prev_hash, canonical(first))
    assert khata.verify_chain() is None


def test_a_customer_id_cannot_be_added_twice() -> None:
    first = confirm(NewCustomer(RAHIM, Name("রহিম"), Category.NEW), NOON, "a")
    khata, _ = Khata.empty().record(first, DHAKA)
    again = confirm(NewCustomer(RAHIM, Name("রহিম ২"), Category.REGULAR), NOON, "b")
    with pytest.raises(ValueError, match="already"):
        khata.record(again, DHAKA)


def test_verify_chain_names_first_tampered_line() -> None:
    khata = Khata.empty()
    for amount in (100, 200, 300):
        khata, _ = put(khata, NewEntry(KARIM, CREDIT, Taka(amount)))
    assert khata.verify_chain() is None
    lines = list(khata.lines)
    tampered = lines[1]
    assert isinstance(tampered, Entry)
    lines[1] = dataclasses.replace(tampered, amount=Taka(2_000))
    assert Khata(tuple(lines)).verify_chain() == 1


def test_record_rejects_a_naive_confirmation_time() -> None:
    naive = datetime(2026, 12, 11, 12, 0)
    with pytest.raises(ValueError, match="timezone"):
        Khata.empty().record(confirm(NewEntry(KARIM, CREDIT, Taka(500)), naive, "d1"), DHAKA)


@pytest.mark.parametrize(
    "proposal",
    [
        NewEntry(KARIM, CREDIT, Taka(0)),
        NewEntry(KARIM, PAYMENT, Taka(-5)),
        NewEntry(KARIM, REVERSAL, Taka(500)),
    ],
    ids=["zero", "negative", "reversal-kind"],
)
def test_record_rejects_an_impossible_new_entry(proposal: NewEntry) -> None:
    with pytest.raises(ValueError, match="new entry"):
        Khata.empty().record(confirm(proposal, NOON, "d1"), DHAKA)


def test_queries_refuse_a_naive_now() -> None:
    khata, _ = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    with pytest.raises(ValueError, match="timezone"):
        khata.entries_today(datetime(2026, 12, 11, 12, 0), DHAKA)


def _corrupt(*reversals: tuple[str, str | None]) -> Khata:
    """One real credit, then hand-made reversal lines (id, reverses) as a bad file might hold."""
    khata, credit = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    bad = tuple(
        dataclasses.replace(
            credit,
            id=EntryId(line_id),
            kind=REVERSAL,
            reverses=None if target is None else EntryId(target),
        )
        for line_id, target in reversals
    )
    return Khata((*khata.lines, *bad))


@pytest.mark.parametrize(
    "reversals",
    [
        (("e000002", None),),
        (("e000002", "e999999"),),
        (("e000002", "e000002"),),
        (("e000002", "e000003"), ("e000003", "e000002")),
    ],
    ids=["no-target", "missing-target", "reverses-itself", "reversal-cycle"],
)
def test_outstanding_refuses_a_reversal_without_a_money_target(
    reversals: tuple[tuple[str, str | None], ...],
) -> None:
    with pytest.raises(ValueError, match="to reverse"):
        _corrupt(*reversals).outstanding(KARIM)

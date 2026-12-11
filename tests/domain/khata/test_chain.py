import dataclasses
from datetime import datetime, timedelta, timezone

import pytest

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.chain import GENESIS, canonical, first_broken, link, tail_hash
from bakikhata.domain.khata.entry import CustomerAdded, Entry, EntryId, EntryKind, Tier
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka

DHAKA = timezone(timedelta(hours=6))
AT = datetime(2026, 12, 11, 10, 30, tzinfo=DHAKA)

GOLDEN = (
    '{"amount":500,"at":"2026-12-11T10:30:00+06:00","confidence":null,"customer":"c01",'
    '"draft_id":"d1","id":"e000001","kind":"credit","prev_hash":"' + "0" * 64 + '",'
    '"raw_input":"করিমের ৫০০ বাকি","reverses":null,"source":"text","tier":"rules","type":"entry"}'
)


def bangla_entry() -> Entry:
    return Entry(
        id=EntryId("e000001"),
        at=AT,
        customer=CustomerId("c01"),
        kind=EntryKind.CREDIT,
        amount=Taka(500),
        draft_id="d1",
        raw_input="করিমের ৫০০ বাকি",
        source="text",
        reverses=None,
        confidence=None,
        tier=Tier.RULES,
        prev_hash=GENESIS,
    )


def test_canonical_is_stable_and_keeps_bangla() -> None:
    assert canonical(bangla_entry()) == canonical(bangla_entry())
    assert canonical(bangla_entry()) == GOLDEN


def test_canonical_marks_a_customer_added_line() -> None:
    line = CustomerAdded(
        id=EntryId("e000002"),
        at=AT,
        customer=CustomerId("c02"),
        name="রহিম",
        category=Category.NEW,
        draft_id="d2",
        prev_hash=GENESIS,
    )
    text = canonical(line)
    assert '"type":"customer_added"' in text
    assert '"category":"new"' in text
    assert '"name":"রহিম"' in text


def test_canonical_refuses_a_naive_datetime() -> None:
    with pytest.raises(ValueError, match="timezone"):
        canonical(dataclasses.replace(bangla_entry(), at=datetime(2026, 12, 11, 10, 30)))


def test_link_changes_when_any_byte_changes() -> None:
    text = canonical(bangla_entry())
    base = link(GENESIS, text)
    assert len(base) == 64
    for i in range(len(text)):
        changed = text[:i] + ("x" if text[i] != "x" else "y") + text[i + 1 :]
        assert link(GENESIS, changed) != base
    assert link("1" + GENESIS[1:], text) != base


def test_first_broken_is_none_for_an_empty_chain() -> None:
    assert first_broken(()) is None


def test_first_broken_names_a_first_line_not_on_genesis() -> None:
    assert first_broken((dataclasses.replace(bangla_entry(), prev_hash="f" * 64),)) == 0


def _three_line_chain() -> tuple[Entry, ...]:
    lines = [bangla_entry()]
    for number in (2, 3):
        prev = lines[-1]
        lines.append(
            dataclasses.replace(
                bangla_entry(),
                id=EntryId(f"e{number:06d}"),
                prev_hash=link(prev.prev_hash, canonical(prev)),
            )
        )
    return tuple(lines)


def test_known_limit_an_edit_to_the_last_line_is_not_seen_from_lines_alone() -> None:
    # Only the next line vouches for a line; a stored head hash would for the last one.
    lines = _three_line_chain()
    assert first_broken(lines) is None
    edited = (*lines[:-1], dataclasses.replace(lines[-1], amount=Taka(9_999)))
    assert first_broken(edited) is None


def test_known_limit_a_dropped_last_line_is_not_seen_from_lines_alone() -> None:
    assert first_broken(_three_line_chain()[:-1]) is None


def test_tail_hash_is_genesis_when_empty_else_the_link_after_the_last_line() -> None:
    lines = _three_line_chain()
    assert tail_hash(()) == GENESIS
    assert tail_hash(lines[:2]) == lines[2].prev_hash
    assert tail_hash(lines) == link(lines[-1].prev_hash, canonical(lines[-1]))

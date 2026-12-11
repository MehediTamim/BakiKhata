"""decode() accepts exactly canonical rows and nothing else."""

import json
from collections.abc import Callable
from typing import Any

import pytest

from bakikhata.domain.conversation.draft import Correction, NewCustomer, NewEntry, Undo
from bakikhata.domain.customers.customer import Name
from bakikhata.domain.khata.chain import canonical
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from bakikhata.infrastructure.storage.khata_lines import decode
from tests.domain.khata.builders import DHAKA, KARIM, NOON, RAHIM, confirm, put

_TIGHT = (",", ":")


def _every_kind() -> Khata:
    khata, _ = Khata().record(
        confirm(NewCustomer(KARIM, Name("করিম"), Category.NEW), NOON, "d0"), DHAKA
    )
    khata, credit = put(khata, NewEntry(KARIM, EntryKind.CREDIT, Taka(500)))
    khata, _ = put(khata, NewEntry(KARIM, EntryKind.PAYMENT, Taka(100)))
    khata, _ = put(khata, Undo(credit.id))
    khata, second = put(khata, NewEntry(RAHIM, EntryKind.CREDIT, Taka(300)))
    khata, _ = put(khata, Correction(second.id, Taka(350)))
    return khata


def test_decode_round_trips_every_line_kind() -> None:
    khata = _every_kind()
    assert len(khata.lines) >= 7
    for line in khata.lines:
        assert decode(canonical(line)) == line


def _entry_text() -> str:
    return canonical(_every_kind().lines[1])


@pytest.mark.parametrize(
    "redump",
    [
        lambda d: json.dumps(d, sort_keys=True, ensure_ascii=False, indent=1),
        lambda d: json.dumps(d, sort_keys=True, ensure_ascii=True, separators=(",", ":")),
        lambda d: json.dumps(
            {**d, "extra": 1}, sort_keys=True, ensure_ascii=False, separators=_TIGHT
        ),
    ],
    ids=["indent", "ascii_escapes", "extra_key"],
)
def test_decode_rejects_non_canonical_text(redump: Callable[[dict[str, Any]], str]) -> None:
    original = _entry_text()
    with pytest.raises(ValueError):
        decode(redump(json.loads(original)))


def test_decode_rejects_naive_time_and_unknown_type() -> None:
    data = json.loads(_entry_text())
    naive = {**data, "at": "2026-12-11T12:00:00"}
    unknown = {**data, "type": "mystery"}
    for bad in (naive, unknown):
        text = json.dumps(bad, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        with pytest.raises(ValueError):
            decode(text)


@pytest.mark.parametrize(
    "change",
    [{"kind": "gift"}, {"amount": True}, {"amount": "5"}, {"confidence": 1}, {"tier": "magic"}],
)
def test_decode_rejects_bad_values(change: dict[str, object]) -> None:
    text = json.dumps(
        {**json.loads(_entry_text()), **change},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    with pytest.raises(ValueError):
        decode(text)


@pytest.mark.parametrize("text", ["", "[]", "not json", "{}", '"x"'])
def test_decode_rejects_non_rows(text: str) -> None:
    with pytest.raises(ValueError):
        decode(text)

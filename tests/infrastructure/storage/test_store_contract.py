"""Both KhataStore implementations obey the same contract."""

import dataclasses
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bakikhata.application.errors import KhataConflict, KhataWriteFailed
from bakikhata.application.ports import KhataStore
from bakikhata.domain.khata.entry import Entry
from bakikhata.domain.khata.khata import Khata
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from tests.domain.khata.builders import credit
from tests.fakes.in_memory_khata import InMemoryKhata

Factory = Callable[[Path], KhataStore]
FACTORIES: list[Factory] = [
    lambda tmp: JsonlKhata(tmp / "khata.jsonl"),
    lambda tmp: InMemoryKhata(),
]


@pytest.fixture(params=FACTORIES, ids=["jsonl", "memory"])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> KhataStore:
    factory: Factory = request.param
    return factory(tmp_path)


def test_new_store_loads_empty(store: KhataStore) -> None:
    loaded = store.load()
    assert loaded.khata == Khata()
    assert loaded.torn_tail_bytes == 0


def test_appended_lines_load_back_equal(store: KhataStore) -> None:
    khata, lines = credit(Khata())
    store.append(lines)
    assert store.load().khata == khata


def test_empty_append_changes_nothing(store: KhataStore, tmp_path: Path) -> None:
    store.append(())
    assert store.load().khata == Khata()
    assert not (tmp_path / "khata.jsonl").exists()


def test_same_confirm_twice_is_one_line(store: KhataStore) -> None:
    khata, first = credit(Khata())
    khata, second = credit(khata)
    store.append(first)
    store.append(second)
    assert len(store.load().khata.lines) == 1


def test_stale_second_append_is_refused(store: KhataStore) -> None:
    # A double-tapped "yes": two requests record the same draft on the same loaded khata.
    loaded = store.load().khata
    _, first = credit(loaded)
    _, second = credit(loaded)
    store.append(first)
    with pytest.raises(KhataConflict):
        store.append(second)
    khata = store.load().khata
    assert len(khata.lines) == 1
    assert khata.verify_chain() is None


def _recorded_entry() -> Entry:
    entry = credit(Khata())[1][0]
    assert isinstance(entry, Entry)
    return entry


@pytest.mark.parametrize(
    "change",
    [
        {"confidence": 1},
        {"confidence": float("nan")},
        {"raw_input": "karim \ud800"},
    ],
    ids=["int_confidence", "nan_confidence", "lone_surrogate"],
)
def test_unreadable_line_is_refused_before_writing(
    store: KhataStore, tmp_path: Path, change: dict[str, Any]
) -> None:
    bad = dataclasses.replace(_recorded_entry(), **change)
    with pytest.raises(KhataWriteFailed, match="line would not read back"):
        store.append((bad,))
    assert store.load().khata == Khata()
    assert not (tmp_path / "khata.jsonl").exists()

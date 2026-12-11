"""open_khata: load the store once, build the shop book, keep the torn-tail notice."""

from pathlib import Path

import pytest

from bakikhata.application.errors import KhataCorrupted, KhataReadFailed
from bakikhata.domain.conversation.replies_changes import TORN_NOTICE
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from bakikhata.interface.api.startup import StartupReport, open_khata
from tests.application.shop_fixtures import NOON
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.interface.api.khata_kit import BORO_RAHIM, KARIM, ROSTER, add_customer, seeded


def _two_rows(path: Path) -> JsonlKhata:
    store = JsonlKhata(path)
    seeded(store, (KARIM, EntryKind.CREDIT, 500, NOON), (KARIM, EntryKind.PAYMENT, 100, NOON))
    return store


def test_clean_khata_has_no_notice() -> None:
    assert open_khata(InMemoryKhata(), ROSTER) == StartupReport(None, None)


def test_torn_tail_gives_the_notice_and_the_last_saved_line(tmp_path: Path) -> None:
    path = tmp_path / "khata.jsonl"
    store = _two_rows(path)
    last = store.load().khata.lines[-1].id
    with path.open("ab") as handle:
        handle.write(b'{"id": "half')
    report = open_khata(JsonlKhata(path), ROSTER)
    assert report == StartupReport(TORN_NOTICE, last)


def test_torn_tail_on_an_empty_file_has_no_last_line(tmp_path: Path) -> None:
    path = tmp_path / "khata.jsonl"
    path.write_bytes(b'{"id": "half')
    assert open_khata(JsonlKhata(path), ROSTER) == StartupReport(TORN_NOTICE, None)


def test_broken_chain_refuses_naming_the_line(tmp_path: Path) -> None:
    path = tmp_path / "khata.jsonl"
    seeded(
        JsonlKhata(path),
        (KARIM, EntryKind.CREDIT, 500, NOON),
        (KARIM, EntryKind.PAYMENT, 100, NOON),
        (KARIM, EntryKind.CREDIT, 200, NOON),
    )
    first, second, third = path.read_text().splitlines()
    path.write_text(f"{first}\n{second.replace('100', '101')}\n{third}\n")
    with pytest.raises(KhataCorrupted) as refused:
        open_khata(JsonlKhata(path), ROSTER)
    assert refused.value.line_number == 2


def test_unreadable_khata_refuses(tmp_path: Path) -> None:
    with pytest.raises(KhataReadFailed):
        open_khata(JsonlKhata(tmp_path), ROSTER)


def test_added_id_clashing_with_the_roster_refuses() -> None:
    store = InMemoryKhata()
    add_customer(store, BORO_RAHIM, "জামাল", Category.NEW)
    with pytest.raises(ValueError, match="already on the roster"):
        open_khata(store, ROSTER)

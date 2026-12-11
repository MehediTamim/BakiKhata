"""JsonlKhata keeps the loaded khata in memory and re-reads the file only when it changed."""

import os
from pathlib import Path

import pytest

from bakikhata.application.errors import KhataCorrupted
from bakikhata.domain.khata.chain import canonical
from bakikhata.domain.khata.entry import Line
from bakikhata.domain.khata.khata import Khata
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from tests.domain.khata.builders import credit


def _three() -> Khata:
    khata, _ = credit(Khata(), "d1", 100)
    khata, _ = credit(khata, "d2", 200)
    khata, _ = credit(khata, "d3", 50)
    return khata


def _rows(lines: tuple[Line, ...]) -> bytes:
    return b"".join(canonical(line).encode() + b"\n" for line in lines)


def test_a_second_load_of_an_unchanged_file_is_served_from_memory(tmp_path: Path) -> None:
    path = tmp_path / "khata.jsonl"
    path.write_bytes(_rows(_three().lines))
    store = JsonlKhata(path)
    first = store.load()
    assert store.load().khata is first.khata


def test_after_an_append_memory_matches_a_fresh_read_of_the_file(tmp_path: Path) -> None:
    khata = _three()
    path = tmp_path / "khata.jsonl"
    path.write_bytes(_rows(khata.lines[:2]))
    store = JsonlKhata(path)
    store.load()
    store.append(khata.lines[2:])
    assert store.load().khata.lines == khata.lines
    assert JsonlKhata(path).load().khata.lines == khata.lines


def test_a_line_written_by_another_store_is_seen(tmp_path: Path) -> None:
    khata = _three()
    path = tmp_path / "khata.jsonl"
    path.write_bytes(_rows(khata.lines[:2]))
    store = JsonlKhata(path)
    store.load()
    other = JsonlKhata(path)
    other.load()
    other.append(khata.lines[2:])
    assert store.load().khata.lines == khata.lines


def test_a_hand_edit_after_the_first_load_is_still_caught(tmp_path: Path) -> None:
    path = tmp_path / "khata.jsonl"
    path.write_bytes(_rows(_three().lines))
    store = JsonlKhata(path)
    store.load()
    before = path.stat().st_mtime_ns
    path.write_bytes(path.read_bytes().replace(b'"amount":100', b'"amount":900'))
    os.utime(path, ns=(before + 1_000_000_000, before + 1_000_000_000))  # a person edits later
    with pytest.raises(KhataCorrupted):
        store.load()


def test_a_torn_tail_is_reported_once_not_on_every_load(tmp_path: Path) -> None:
    path = tmp_path / "khata.jsonl"
    path.write_bytes(_rows(_three().lines[:2]) + b'{"amount":5')
    store = JsonlKhata(path)
    assert store.load().torn_tail_bytes == 11
    assert store.load().torn_tail_bytes == 0

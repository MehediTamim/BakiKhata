"""JsonlKhata against the real filesystem: torn tails, edits, disk full, bad paths."""

import errno
import os
from pathlib import Path

import pytest

from bakikhata.application.errors import KhataCorrupted, KhataReadFailed, KhataWriteFailed
from bakikhata.domain.conversation.draft import Correction
from bakikhata.domain.khata.chain import canonical
from bakikhata.domain.khata.entry import Entry, Line
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.money import Taka
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from tests.domain.khata.builders import DHAKA, NOON, confirm, credit


def _three() -> tuple[Khata, Entry]:
    khata, _ = credit(Khata(), "d1", 100)
    khata, _ = credit(khata, "d2", 200)
    khata, lines = credit(khata, "d3", 50)
    entry = lines[-1]
    assert isinstance(entry, Entry)
    return khata, entry


def _rows(lines: tuple[Line, ...]) -> bytes:
    return b"".join(canonical(line).encode() + b"\n" for line in lines)


def _store(tmp_path: Path, content: bytes) -> JsonlKhata:
    path = tmp_path / "khata.jsonl"
    path.write_bytes(content)
    return JsonlKhata(path)


def test_torn_tail_is_moved_aside_and_rest_loads(tmp_path: Path) -> None:
    khata, _ = _three()
    store = _store(tmp_path, _rows(khata.lines[:2]) + b'{"amount":5')
    loaded = store.load()
    assert loaded.khata.lines == khata.lines[:2]
    assert loaded.torn_tail_bytes == 11
    assert (tmp_path / "khata.jsonl.torn").read_bytes() == b'{"amount":5\n'
    assert (tmp_path / "khata.jsonl").read_bytes().endswith(b"\n")


def test_append_after_torn_tail_is_not_glued(tmp_path: Path) -> None:
    khata, _ = _three()
    store = _store(tmp_path, _rows(khata.lines[:2]) + b'{"amount":5')
    store.load()
    store.append(khata.lines[2:])
    loaded = store.load()
    assert loaded.khata.lines == khata.lines
    assert loaded.khata.verify_chain() is None
    assert loaded.torn_tail_bytes == 0


@pytest.mark.parametrize(
    "garbage", [b"", b"\xff\xfe", b"garbage"], ids=["empty_row", "not_utf8", "text"]
)
def test_empty_or_non_utf8_row_is_unreadable(tmp_path: Path, garbage: bytes) -> None:
    khata, _ = _three()
    first, _, last = (canonical(line).encode() for line in khata.lines)
    store = _store(tmp_path, first + b"\n" + garbage + b"\n" + last + b"\n")
    with pytest.raises(KhataCorrupted) as caught:
        store.load()
    assert (caught.value.line_number, caught.value.reason) == (2, "unreadable")


def test_hand_edited_amount_breaks_chain_at_that_line(tmp_path: Path) -> None:
    khata, _ = _three()
    rows = [canonical(line) for line in khata.lines]
    rows[1] = rows[1].replace('"amount":200', '"amount":999')
    store = _store(tmp_path, "".join(f"{row}\n" for row in rows).encode())
    with pytest.raises(KhataCorrupted) as caught:
        store.load()
    assert (caught.value.line_number, caught.value.reason) == (2, "chain")


def test_disk_full_mid_write_leaves_file_identical(tmp_path: Path) -> None:
    khata, entry = _three()
    before = _rows(khata.lines)
    calls: list[int] = []

    def full_disk(fd: int, data: bytes) -> int:
        calls.append(len(data))
        if len(calls) > 1:
            raise OSError(errno.ENOSPC, "no space")
        return os.write(fd, data[:10])

    path = tmp_path / "khata.jsonl"
    path.write_bytes(before)
    store = JsonlKhata(path, write=full_disk)
    _, lines = khata.record(confirm(Correction(entry.id, Taka(60)), NOON, "dx"), DHAKA)
    assert len(lines) == 2
    with pytest.raises(KhataWriteFailed) as caught:
        store.append(lines)
    assert isinstance(caught.value.__cause__, OSError)
    assert path.read_bytes() == before


def test_zero_byte_write_is_a_failure_not_a_hang(tmp_path: Path) -> None:
    khata, _ = _three()
    store = JsonlKhata(tmp_path / "khata.jsonl", write=lambda fd, data: 0)
    with pytest.raises(KhataWriteFailed):
        store.append(khata.lines)
    assert not (tmp_path / "khata.jsonl").exists()


def test_unwritable_directory_raises_write_failed(tmp_path: Path) -> None:
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x")
    khata, _ = _three()
    with pytest.raises(KhataWriteFailed):
        JsonlKhata(blocker / "khata.jsonl").append(khata.lines)


def test_missing_parent_directory_is_created(tmp_path: Path) -> None:
    khata, _ = _three()
    store = JsonlKhata(tmp_path / "a" / "b" / "khata.jsonl")
    store.append(khata.lines)
    assert store.load().khata == khata


def test_bangla_text_is_stored_raw(tmp_path: Path) -> None:
    khata, _ = _three()
    store = JsonlKhata(tmp_path / "khata.jsonl")
    store.append(khata.lines)
    data = (tmp_path / "khata.jsonl").read_bytes()
    assert "করিমের".encode() in data
    assert b"\\u" not in data


def test_khata_path_is_a_directory_raises_read_failed(tmp_path: Path) -> None:
    (tmp_path / "khata.jsonl").mkdir()
    with pytest.raises(KhataReadFailed) as caught:
        JsonlKhata(tmp_path / "khata.jsonl").load()
    assert isinstance(caught.value.__cause__, OSError)


def test_torn_sidecar_unwritable_raises_read_failed(tmp_path: Path) -> None:
    khata, _ = _three()
    content = _rows(khata.lines[:2]) + b'{"amount":5'
    store = _store(tmp_path, content)
    (tmp_path / "khata.jsonl.torn").mkdir()
    with pytest.raises(KhataReadFailed):
        store.load()
    assert (tmp_path / "khata.jsonl").read_bytes() == content


def test_deeply_nested_row_is_unreadable(tmp_path: Path) -> None:
    store = _store(tmp_path, b"[" * 100000 + b"\n")
    with pytest.raises(KhataCorrupted) as caught:
        store.load()
    assert (caught.value.line_number, caught.value.reason) == (1, "unreadable")

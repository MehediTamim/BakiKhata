"""check_file reads a khata without ever changing it: no truncate, no sidecar, no file."""

from pathlib import Path

import pytest

from bakikhata.application.errors import KhataCorrupted, KhataReadFailed
from bakikhata.domain.khata.chain import canonical
from bakikhata.domain.khata.khata import Khata
from bakikhata.infrastructure.storage.khata_check import KhataCheck, check_file
from tests.domain.khata.builders import credit


def _rows() -> list[str]:
    khata, _ = credit(Khata(), "d1", 100)
    khata, _ = credit(khata, "d2", 200)
    khata, _ = credit(khata, "d3", 50)
    return [canonical(line) for line in khata.lines]


def _write(tmp_path: Path, rows: list[str], tail: bytes = b"") -> Path:
    path = tmp_path / "khata.jsonl"
    path.write_bytes("".join(f"{row}\n" for row in rows).encode() + tail)
    return path


def test_missing_file_checks_as_empty(tmp_path: Path) -> None:
    assert check_file(tmp_path / "nope.jsonl") == KhataCheck(0, 0)
    assert not (tmp_path / "nope.jsonl").exists()


def test_clean_file_counts_its_lines(tmp_path: Path) -> None:
    assert check_file(_write(tmp_path, _rows())) == KhataCheck(3, 0)


def test_check_leaves_a_torn_file_untouched(tmp_path: Path) -> None:
    path = _write(tmp_path, _rows()[:2], b'{"amount":5')
    before = path.read_bytes()
    assert check_file(path) == KhataCheck(2, 11)
    assert path.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["khata.jsonl"]


def test_broken_chain_names_its_line(tmp_path: Path) -> None:
    rows = _rows()
    rows[1] = rows[1].replace('"amount":200', '"amount":999')
    with pytest.raises(KhataCorrupted) as caught:
        check_file(_write(tmp_path, rows))
    assert (caught.value.line_number, caught.value.reason) == (2, "chain")


def test_unreadable_row_names_its_line(tmp_path: Path) -> None:
    rows = _rows()
    rows[1] = "garbage"
    with pytest.raises(KhataCorrupted) as caught:
        check_file(_write(tmp_path, rows))
    assert (caught.value.line_number, caught.value.reason) == (2, "unreadable")


def test_directory_is_read_failed(tmp_path: Path) -> None:
    with pytest.raises(KhataReadFailed):
        check_file(tmp_path)

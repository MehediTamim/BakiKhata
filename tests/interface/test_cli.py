"""bakikhata verify: exit 0 for a sound khata, 1 for a broken chain, 2 for one it cannot read."""

from pathlib import Path

import pytest

from bakikhata.domain.khata.chain import canonical
from bakikhata.domain.khata.khata import Khata
from bakikhata.interface.cli import main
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


def test_verify_clean_file_exits_zero(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _write(tmp_path, _rows())
    assert main(["verify", "--khata", str(path)]) == 0
    assert capsys.readouterr().out.strip() == "khata ok: 3 lines"


def test_verify_torn_tail_reports_and_exits_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path, _rows(), b'{"amount":5')
    assert main(["verify", "--khata", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "khata ok: 3 lines",
        "torn tail: 11 bytes after the last full line "
        "(left in place; the app moves it to khata.jsonl.torn on start)",
    ]


def test_verify_broken_chain_exits_one_naming_the_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = _rows()
    rows[1] = rows[1].replace('"amount":200', '"amount":999')
    assert main(["verify", "--khata", str(_write(tmp_path, rows))]) == 1
    assert "khata broken at line 2 (chain)" in capsys.readouterr().err


def test_verify_unreadable_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["verify", "--khata", str(tmp_path)]) == 2
    assert capsys.readouterr().err.startswith("khata unreadable: ")


def test_verify_missing_file_is_empty_and_ok(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["verify", "--khata", str(tmp_path / "none.jsonl")]) == 0
    assert capsys.readouterr().out.strip() == "khata ok: 0 lines"


def test_unknown_command_exits_two() -> None:
    with pytest.raises(SystemExit) as caught:
        main(["frobnicate"])
    assert caught.value.code == 2

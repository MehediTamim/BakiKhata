"""seed-demo: demo customers with credits and payments, written through Khata.record."""

from datetime import timedelta, timezone
from pathlib import Path

import pytest

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import Entry
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from bakikhata.infrastructure.storage.khata_check import check_file
from bakikhata.interface.cli import main

ROSTER = Path(__file__).resolve().parents[2] / "eval" / "cases" / "shop.json"
DHAKA = timezone(timedelta(hours=6))


def _seed(path: Path) -> int:
    return main(["seed-demo", "--khata", str(path), "--roster", str(ROSTER)])


def test_seeds_a_chain_that_verify_accepts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "demo" / "khata.jsonl"  # the folder does not exist yet
    assert _seed(path) == 0
    assert "seeded" in capsys.readouterr().out
    assert check_file(path).lines >= 6
    assert main(["verify", "--khata", str(path)]) == 0


def test_balances_come_from_replayed_lines_with_credits_and_payments(tmp_path: Path) -> None:
    path = tmp_path / "khata.jsonl"
    _seed(path)
    khata = JsonlKhata(path).load().khata
    kinds = {line.kind.value for line in khata.lines if isinstance(line, Entry)}
    assert kinds == {"credit", "payment"}
    assert khata.outstanding(CustomerId("c01")).value == 500  # 800 credit, 300 paid
    assert khata.outstanding(CustomerId("c05")).value == 0  # Sumon stays free for the demo


def test_refuses_a_khata_that_already_has_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "khata.jsonl"
    assert _seed(path) == 0
    before = path.read_bytes()
    capsys.readouterr()
    assert _seed(path) == 1
    assert path.read_bytes() == before
    assert "not empty" in capsys.readouterr().err


def test_an_unknown_roster_file_is_a_clear_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        ["seed-demo", "--khata", str(tmp_path / "k.jsonl"), "--roster", str(tmp_path / "no.json")]
    )
    assert code == 2
    assert "roster" in capsys.readouterr().err

"""The verification gate on temporary case files."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from eval import check_verified, label_sheet

NAMES = ("heldout", "adversarial", "followups", "train")


@pytest.fixture
def cases_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shop = {
        "id": "c01", "name_bn": "ক", "name_latin": "k", "nickname_bn": None,
        "nickname_latin": None, "phone": "017", "category": "regular",
        "opening_balance": 0,
    }  # fmt: skip
    (tmp_path / "shop.json").write_text(json.dumps([shop]), encoding="utf-8")
    monkeypatch.setattr(check_verified, "CASES_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def fill(cases_dir: Path, line: Callable[..., str]) -> Callable[[str | None], None]:
    def _fill(verified: str | None) -> None:
        for name in NAMES:
            row = json.loads(line(id="ho-0001", verified_by=verified))
            (cases_dir / f"{name}.jsonl").write_text(
                json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8"
            )

    return _fill


def test_all_verified_passes(fill: Callable[[str | None], None]) -> None:
    fill(label_sheet.VERIFIER)
    assert check_verified.main() == 0


@pytest.mark.parametrize("value", [None, "", "someone", "Mehedi"])
def test_wrong_verified_by_fails(fill: Callable[[str | None], None], value: str | None) -> None:
    fill(value)
    assert check_verified.main() == 1


def test_empty_gated_file_fails(
    fill: Callable[[str | None], None], cases_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fill(label_sheet.VERIFIER)
    (cases_dir / "heldout.jsonl").write_text("", encoding="utf-8")
    assert check_verified.main() == 1
    assert "heldout.jsonl" in capsys.readouterr().out


def test_missing_gated_file_fails_without_traceback(
    fill: Callable[[str | None], None], cases_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fill(label_sheet.VERIFIER)
    (cases_dir / "followups.jsonl").unlink()
    assert check_verified.main() == 1
    assert "missing" in capsys.readouterr().out


def test_invalid_gated_file_names_file_id_and_field(
    fill: Callable[[str | None], None], cases_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fill(label_sheet.VERIFIER)
    row = json.loads((cases_dir / "adversarial.jsonl").read_text(encoding="utf-8"))
    row["expect"]["amount"] = -5
    (cases_dir / "adversarial.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert check_verified.main() == 1
    out = capsys.readouterr().out
    assert "invalid: adversarial.jsonl ho-0001 amount" in out and "missing" not in out


def test_excluded_files_are_ignored(
    fill: Callable[[str | None], None], cases_dir: Path, line: Callable[..., str]
) -> None:
    fill(label_sheet.VERIFIER)
    (cases_dir / "heldout.excluded.jsonl").write_text(line(id="ho-0002") + "\n", encoding="utf-8")
    assert check_verified.main() == 0

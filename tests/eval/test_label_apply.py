"""Label sheet apply: Excel-shaped inputs, gate on ok values, safe writes. Synthetic cases only."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from eval import label_sheet
from tests.eval.sheet_helpers import EXPECT, _cases, _export, _multi, _read, _write, make_cases_file


@pytest.fixture
def cases_file(tmp_path: Path, line: Callable[..., str]) -> Path:
    return make_cases_file(tmp_path, line)


def _mark(cases_file: Path, tmp_path: Path, **cells: str) -> tuple[Path, list[dict[str, str]]]:
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    rows[0].update(cells)
    return sheet, rows


@pytest.mark.parametrize("value", ["TRUE", " yes ", "1", "Y"])
def test_ok_spellings_verify(cases_file: Path, tmp_path: Path, value: str) -> None:
    sheet, rows = _mark(cases_file, tmp_path, ok=value)
    _write(sheet, rows)
    assert label_sheet.apply(cases_file, sheet) == 1


@pytest.mark.parametrize("value", ["n", "No", "false", "0", ""])
def test_not_ok_spellings_leave_case(cases_file: Path, tmp_path: Path, value: str) -> None:
    sheet, rows = _mark(cases_file, tmp_path, ok=value)
    _write(sheet, rows)
    assert label_sheet.apply(cases_file, sheet) == 0


def test_unknown_ok_rejects_file(
    cases_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet, rows = _mark(cases_file, tmp_path, ok="maybe")
    _write(sheet, rows)
    before = cases_file.read_bytes()
    with pytest.raises(SystemExit):
        label_sheet.apply(cases_file, sheet)
    assert "invalid: ho-0001 ok" in capsys.readouterr().out
    assert cases_file.read_bytes() == before


def test_blank_rows_are_skipped(cases_file: Path, tmp_path: Path) -> None:
    sheet, rows = _mark(cases_file, tmp_path, ok="y")
    rows.append(dict.fromkeys(label_sheet.COLUMNS, ""))
    rows.append(dict.fromkeys(label_sheet.COLUMNS, "  "))
    _write(sheet, rows)
    assert label_sheet.apply(cases_file, sheet) == 1


def test_duplicate_id_rejects_file(
    cases_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet, rows = _mark(cases_file, tmp_path, ok="y")
    rows.append(dict(rows[0], amount="900"))
    _write(sheet, rows)
    before = cases_file.read_bytes()
    with pytest.raises(SystemExit):
        label_sheet.apply(cases_file, sheet)
    assert "invalid: ho-0001 duplicate" in capsys.readouterr().out
    assert cases_file.read_bytes() == before


def test_integral_decimal_amount_accepted_fraction_rejected(
    cases_file: Path, tmp_path: Path
) -> None:
    sheet, rows = _mark(cases_file, tmp_path, ok="y", amount="700.0")
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    assert _cases(cases_file)[0]["expect"]["amount"] == 700  # type: ignore[index]
    sheet, rows = _mark(cases_file, tmp_path, ok="y", amount="700.5")
    _write(sheet, rows)
    with pytest.raises(SystemExit):
        label_sheet.apply(cases_file, sheet)


def test_bangla_digit_amount_accepted(cases_file: Path, tmp_path: Path) -> None:
    sheet, rows = _mark(cases_file, tmp_path, ok="y", amount="৮০০")
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    assert _cases(cases_file)[0]["expect"]["amount"] == 800  # type: ignore[index]


def test_zero_changes_does_not_rewrite(
    cases_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet = _export(cases_file, tmp_path)
    before = cases_file.stat()
    assert label_sheet.apply(cases_file, sheet) == 0
    after = cases_file.stat()
    assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
    assert "applied 0" in capsys.readouterr().out


def test_file_mode_kept_and_no_temp_left(cases_file: Path, tmp_path: Path) -> None:
    cases_file.chmod(0o640)
    sheet, rows = _mark(cases_file, tmp_path, ok="y")
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    assert cases_file.stat().st_mode & 0o777 == 0o640
    assert not list(cases_file.parent.glob("*.tmp"))


def test_temp_removed_when_replace_fails(
    cases_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sheet, rows = _mark(cases_file, tmp_path, ok="y")
    _write(sheet, rows)

    def boom(*_: object) -> None:
        raise OSError

    monkeypatch.setattr("eval.label_apply.os.replace", boom)
    with pytest.raises(OSError):
        label_sheet.apply(cases_file, sheet)
    assert not list(cases_file.parent.glob("*.tmp"))


def test_summary_lists_partial_cases(
    cases_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    turns = json.loads(_multi("fu-0002"))
    turns["turns"].insert(1, {"say": "ঠিক আছে", "after_s": 5, "expect": EXPECT})
    with cases_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(turns, ensure_ascii=False) + "\n")
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    rows[0]["ok"] = "y"
    by_id = {r["id"]: r for r in rows}
    by_id["fu-0002#1"]["ok"] = "y"  # fu-0002#2 stays unchecked
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    out = capsys.readouterr().out
    assert "applied 1" in out and "partial: fu-0002" in out and "skipped (not ok) 2" in out

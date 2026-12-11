"""Label sheet export/apply on synthetic cases in tmp_path; never touches real case files."""

from collections.abc import Callable
from pathlib import Path

import pytest

from eval import label_sheet
from tests.eval.sheet_helpers import SAY2, _cases, _export, _read, _write, make_cases_file


@pytest.fixture
def cases_file(tmp_path: Path, line: Callable[..., str]) -> Path:
    return make_cases_file(tmp_path, line)


def test_export_columns_rows_and_bom(cases_file: Path, tmp_path: Path) -> None:
    sheet = _export(cases_file, tmp_path)
    assert sheet.read_bytes().startswith(b"\xef\xbb\xbf")
    rows = _read(sheet)
    assert [r["id"] for r in rows] == ["ho-0001", "ho-0002", "fu-0001#1", "fu-0001#2"]
    assert list(rows[0]) == list(label_sheet.COLUMNS)
    assert rows[0]["ok"] == "" and rows[0]["tags"] == "clean" and rows[0]["amount"] == "500"
    assert rows[3]["behaviour"] == "" and rows[3]["say"] == "হ্যাঁ"


def test_export_then_apply_with_ok_marks_verified(cases_file: Path, tmp_path: Path) -> None:
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    rows[0]["ok"] = "Y"
    rows[2]["ok"] = "y"  # fu-0001's null-expect turn needs no ok
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    done = _cases(cases_file)
    assert [c["verified_by"] for c in done] == ["mehedi", None, "mehedi"]


def test_apply_with_edited_amount_changes_the_label(cases_file: Path, tmp_path: Path) -> None:
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    rows[1].update(ok="y", amount="900", tags="clean typo")
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    case = _cases(cases_file)[1]
    assert case["expect"]["amount"] == 900  # type: ignore[index]
    assert case["tags"] == ["clean", "typo"] and case["verified_by"] == "mehedi"


def test_untouched_lines_stay_byte_identical(cases_file: Path, tmp_path: Path) -> None:
    before = cases_file.read_bytes().split(b"\n")
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    rows[0]["ok"] = "y"
    rows[2]["ok"] = "n"
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    after = cases_file.read_bytes().split(b"\n")
    assert after[1:] == before[1:] and after[0] != before[0]


def test_multi_turn_needs_every_expect_turn_ok(cases_file: Path, tmp_path: Path) -> None:
    sheet = _export(cases_file, tmp_path)
    before = cases_file.read_bytes()
    _write(sheet, _read(sheet))  # no ok anywhere
    label_sheet.apply(cases_file, sheet)
    assert cases_file.read_bytes() == before


def test_apply_rejects_whole_file_when_one_row_invalid(
    cases_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet = _export(cases_file, tmp_path)
    before = cases_file.read_bytes()
    rows = _read(sheet)
    rows[0]["ok"] = "y"
    rows[1].update(ok="y", amount="")  # do/add_credit with no amount is invalid
    _write(sheet, rows)
    with pytest.raises(SystemExit):
        label_sheet.apply(cases_file, sheet)
    assert cases_file.read_bytes() == before
    out = capsys.readouterr().out
    assert "ho-0002" in out and "amount" in out and "ho-0001" not in out


def test_apply_rejects_changed_say(cases_file: Path, tmp_path: Path) -> None:
    sheet = _export(cases_file, tmp_path)
    before = cases_file.read_bytes()
    rows = _read(sheet)
    rows[0].update(ok="y", say=rows[0]["say"] + " ")
    _write(sheet, rows)
    with pytest.raises(SystemExit):
        label_sheet.apply(cases_file, sheet)
    assert cases_file.read_bytes() == before


def test_round_trip_keeps_bangla_text_byte_identical(cases_file: Path, tmp_path: Path) -> None:
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    for row in rows:
        row["ok"] = "y"
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    after = cases_file.read_text(encoding="utf-8")
    assert SAY2 in after and "হ্যাঁ" in after and "\\u" not in after

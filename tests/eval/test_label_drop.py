"""ok=drop moves a case line to <stem>.excluded.jsonl. Synthetic cases only."""

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from eval import label_sheet
from tests.eval.sheet_helpers import _export, _read, _write, make_cases_file


@pytest.fixture
def cases_file(tmp_path: Path, line: Callable[..., str]) -> Path:
    return make_cases_file(tmp_path, line)


def _drop(cases_file: Path, tmp_path: Path, **marks: str) -> None:
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    for row in rows:
        row["ok"] = marks.get(row["id"], "")
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)


def _ids(path: Path) -> list[str]:
    return [line.split('"id": "')[1][:7] for line in path.read_text(encoding="utf-8").splitlines()]


def test_drop_moves_the_line_and_prints_the_id(
    cases_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    original = cases_file.read_bytes().split(b"\n")[1]
    _drop(cases_file, tmp_path, **{"ho-0002": "DROP", "ho-0001": "y"})
    excluded = tmp_path / "heldout.excluded.jsonl"
    assert _ids(cases_file) == ["ho-0001", "fu-0001"]
    assert excluded.read_bytes() == original + b"\n"
    assert "dropped: ho-0002" in capsys.readouterr().out


def test_drop_appends_to_an_existing_excluded_file(cases_file: Path, tmp_path: Path) -> None:
    excluded = tmp_path / "heldout.excluded.jsonl"
    excluded.write_text('{"id": "ho-0099"}', encoding="utf-8")
    _drop(cases_file, tmp_path, **{"fu-0001#2": "drop"})
    assert _ids(excluded) == ["ho-0099", "fu-0001"]
    assert _ids(cases_file) == ["ho-0001", "ho-0002"]


def test_drop_with_an_invalid_row_writes_neither_file(cases_file: Path, tmp_path: Path) -> None:
    before = cases_file.read_bytes()
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    rows[0]["ok"] = "drop"
    rows[1].update(ok="y", amount="")
    _write(sheet, rows)
    with pytest.raises(SystemExit):
        label_sheet.apply(cases_file, sheet)
    assert cases_file.read_bytes() == before
    assert not (tmp_path / "heldout.excluded.jsonl").exists()


def test_excluded_file_is_written_before_the_case_file(
    cases_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = cases_file.read_bytes()
    real_replace = os.replace
    calls: list[str] = []

    def replace_once(src: str, dst: Path) -> None:
        calls.append(Path(dst).name)
        if len(calls) > 1:
            raise OSError
        real_replace(src, dst)

    monkeypatch.setattr("eval.label_apply.os.replace", replace_once)
    with pytest.raises(OSError):
        _drop(cases_file, tmp_path, **{"ho-0001": "drop"})
    assert calls == ["heldout.excluded.jsonl", "heldout.jsonl"]
    assert cases_file.read_bytes() == before  # the case is in both files, never in neither
    assert _ids(tmp_path / "heldout.excluded.jsonl") == ["ho-0001"]


def test_reapplying_a_sheet_with_a_drop_is_safe(cases_file: Path, tmp_path: Path) -> None:
    sheet = _export(cases_file, tmp_path)
    rows = _read(sheet)
    rows[1]["ok"] = "drop"  # ho-0002
    _write(sheet, rows)
    label_sheet.apply(cases_file, sheet)
    label_sheet.apply(cases_file, sheet)  # a later sitting: same sheet, the drop row still there
    assert _ids(tmp_path / "heldout.excluded.jsonl") == ["ho-0002"]
    assert _ids(cases_file) == ["ho-0001", "fu-0001"]


def test_rerun_after_a_crash_between_the_writes_keeps_one_copy(
    cases_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_replace = os.replace
    calls: list[str] = []

    def replace_once(src: str, dst: Path) -> None:
        calls.append(Path(dst).name)
        if len(calls) > 1:
            raise OSError
        real_replace(src, dst)

    monkeypatch.setattr("eval.label_apply.os.replace", replace_once)
    with pytest.raises(OSError):
        _drop(cases_file, tmp_path, **{"ho-0001": "drop"})
    monkeypatch.setattr("eval.label_apply.os.replace", real_replace)
    _drop(cases_file, tmp_path, **{"ho-0001": "drop"})
    assert _ids(tmp_path / "heldout.excluded.jsonl") == ["ho-0001"]
    assert _ids(cases_file) == ["ho-0002", "fu-0001"]

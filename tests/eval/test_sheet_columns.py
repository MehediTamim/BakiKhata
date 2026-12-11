"""Sheet context columns, editable language/natural/note and row ids (C1, C2). Synthetic only."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from eval import label_sheet
from tests.eval.sheet_helpers import _cases, _export, _read, _write, make_cases_file

Rows = dict[str, dict[str, str]]
SEED = {
    "balances": {"c04": 2000},
    "today": [
        {"customer": "c04", "kind": "credit", "amount": 300, "ago_s": 45},
        {"customer": "c04", "kind": "payment", "amount": 100, "ago_s": 600},
    ],
}


@pytest.fixture
def cases_file(tmp_path: Path, line: Callable[..., str]) -> Path:
    path = make_cases_file(tmp_path, line)
    seeded = json.loads(line(id="ho-0003", customer="c04", note="owner says check"))
    seeded["seed"] = SEED
    one_turn = json.loads(line(id="fu-0003", customer="c02"))
    turn = {"say": one_turn.pop("say"), "after_s": 0, "expect": one_turn.pop("expect")}
    one_turn["turns"] = [turn]
    with path.open("a", encoding="utf-8") as handle:
        for raw in (seeded, one_turn):
            handle.write(json.dumps(raw, ensure_ascii=False) + "\n")
    return path


def _rows(cases_file: Path, tmp_path: Path) -> tuple[Path, Rows]:
    sheet = _export(cases_file, tmp_path)
    return sheet, {r["id"]: r for r in _read(sheet)}


def _apply(sheet: Path, rows: Rows, cases_file: Path) -> list[dict[str, object]]:
    _write(sheet, list(rows.values()))
    label_sheet.apply(cases_file, sheet)
    return _cases(cases_file)


def test_context_columns_show_language_name_balance_seed_and_after_s(
    cases_file: Path, tmp_path: Path
) -> None:
    _, rows = _rows(cases_file, tmp_path)
    seeded = rows["ho-0003"]
    assert (seeded["language"], seeded["customer_name"], seeded["balance"]) == (
        "bangla", "ফাতেমা", "2200",
    )  # fmt: skip
    assert "c04 credit 300 -45s" in seeded["context"] and "c04 2000" in seeded["context"]
    assert seeded["note"] == "owner says check"
    assert (rows["fu-0001#2"]["after_s"], rows["fu-0001#2"]["customer_name"]) == ("20", "")
    assert (rows["fu-0001#1"]["balance"], rows["ho-0001"]["context"]) == ("1100", "")
    assert rows["fu-0003"]["customer_name"] == "বড় রহিম"


def test_one_turn_case_in_turns_form_uses_the_plain_id(cases_file: Path, tmp_path: Path) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    assert "fu-0003" in rows and "fu-0003#1" not in rows
    rows["fu-0003"]["ok"] = "y"
    assert _apply(sheet, rows, cases_file)[-1]["verified_by"] == "mehedi"


def test_changed_read_only_cells_are_ignored(cases_file: Path, tmp_path: Path) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    rows["fu-0001#1"]["ok"] = "y"
    rows["fu-0001#2"].update(after_s="77", balance="9", context="x", customer_name="y")
    fu = _apply(sheet, rows, cases_file)[2]
    assert fu["verified_by"] == "mehedi" and fu["turns"][1]["after_s"] == 20  # type: ignore[index]


def test_language_is_editable(cases_file: Path, tmp_path: Path) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    rows["ho-0001"].update(ok="y", language="banglish")
    assert _apply(sheet, rows, cases_file)[0]["language"] == "banglish"


def test_unknown_language_rejects_the_file(
    cases_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    rows["ho-0001"].update(ok="y", language="klingon")
    with pytest.raises(SystemExit):
        _apply(sheet, rows, cases_file)
    assert "invalid: ho-0001 language" in capsys.readouterr().out


@pytest.mark.parametrize(("natural", "tagged"), [("n", True), ("y", False), ("", False)])
def test_natural_n_adds_the_unnatural_tag(
    cases_file: Path, tmp_path: Path, natural: str, tagged: bool
) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    rows["ho-0001"].update(ok="y", natural=natural)
    assert ("unnatural" in _apply(sheet, rows, cases_file)[0]["tags"]) is tagged  # type: ignore[operator]


def test_unknown_natural_value_rejects_the_file(
    cases_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    rows["ho-0001"].update(ok="y", natural="maybe")
    with pytest.raises(SystemExit):
        _apply(sheet, rows, cases_file)
    assert "invalid: ho-0001 natural" in capsys.readouterr().out


def test_note_is_stored_and_empty_note_adds_nothing(cases_file: Path, tmp_path: Path) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    rows["ho-0001"].update(ok="y", note="amount sounds high")
    rows["ho-0002"].update(ok="y")
    done = _apply(sheet, rows, cases_file)
    assert done[0]["note"] == "amount sounds high" and "note" not in done[1]


GROUPED = [("1,000", 1000), ("১,০০০", 1000), ("1,00,000", 100000)]


@pytest.mark.parametrize(("cell", "amount"), GROUPED)
def test_thousands_commas_are_stripped(
    cases_file: Path, tmp_path: Path, cell: str, amount: int
) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    rows["ho-0001"].update(ok="y", amount=cell)
    assert _apply(sheet, rows, cases_file)[0]["expect"]["amount"] == amount  # type: ignore[index]


@pytest.mark.parametrize("cell", ["1,5", "10,00", ",500"])
def test_misplaced_commas_reject_the_file(cases_file: Path, tmp_path: Path, cell: str) -> None:
    sheet, rows = _rows(cases_file, tmp_path)
    rows["ho-0001"].update(ok="y", amount=cell)
    with pytest.raises(SystemExit):
        _apply(sheet, rows, cases_file)


def test_export_refuses_an_existing_sheet_unless_forced(cases_file: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    label_sheet.export(cases_file, out)
    with pytest.raises(FileExistsError):
        label_sheet.export(cases_file, out)
    assert label_sheet.export(cases_file, out, force=True)[1] == 6


def test_cli_export_needs_force_to_overwrite(
    cases_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(label_sheet, "REVIEW_DIR", tmp_path / "cli")
    assert label_sheet.main(["export", str(cases_file)]) == 0
    sheet = tmp_path / "cli" / "heldout.csv"
    sheet.write_text("owner work", encoding="utf-8")
    assert label_sheet.main(["export", str(cases_file)]) == 1
    assert sheet.read_text(encoding="utf-8") == "owner work"
    assert label_sheet.main(["export", str(cases_file), "--force"]) == 0

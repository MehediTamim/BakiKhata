"""Run 6 tables on synthetic runs: r5 (no cascade) against r6 (cascade), refusals, determinism."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from eval.label_sheet import VERIFIER
from eval.load import load_cases
from eval.router_system import silent_writes, system_report, system_section, system_turns
from eval.schema import Case
from eval.trace_rows import TurnRow, load_traces

from tests.eval.ablation_helpers import single_lines, turn

SHOP = Path(__file__).parents[2] / "eval" / "cases" / "shop.json"
WRONG: dict[str, Any] = {"amount": 600}
NOTE_LINE = (
    "r5 = the full system without the cascade (eval/ablation.md); r6 = the same with the cascade"
)


def _line(case: int, kind: str = "eval_turn", llm: bool = True, **patch: Any) -> str:
    raw = json.loads(turn(f"ho-000{case}", "heldout", 0, kind, **patch))
    if not llm:
        raw["spans"] = []
    return json.dumps(raw)


def _rows(tmp_path: Path, name: str, lines: list[str]) -> list[TurnRow]:
    path = tmp_path / f"{name}.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return load_traces(path)[1]


def _cases(tmp_path: Path) -> dict[str, list[Case]]:
    folder = tmp_path / "cases"
    folder.mkdir(exist_ok=True)
    shutil.copy(SHOP, folder / "shop.json")
    (folder / "heldout.jsonl").write_text(single_lines(VERIFIER, "SAY"), encoding="utf-8")
    return {"heldout": load_cases(folder / "heldout.jsonl")}


def _r5(tmp_path: Path) -> list[TurnRow]:
    lines = [_line(1), _line(2), _line(3, **WRONG)]
    return _rows(tmp_path, "r5", lines)


def _r6(tmp_path: Path) -> list[TurnRow]:
    lines = [_line(1, llm=False, tier="rules"), _line(2), _line(3)]
    return _rows(tmp_path, "r6", lines)


def _cell(section: list[str], run: str, column: str) -> str:
    header = [c.strip() for c in section[2].strip("|").split("|")]
    for row in section:
        cells = [c.strip() for c in row.strip("|").split("|")]
        if cells[:2] == ["heldout", run]:
            return cells[header.index(column)]
    raise AssertionError(f"no row for {run}")


def test_run6_numbers_on_a_tiny_run(tmp_path: Path) -> None:
    section = system_section(_r5(tmp_path), _r6(tmp_path), _cases(tmp_path))
    assert _cell(section, "r5", "exact label").startswith("2/3")
    assert _cell(section, "r6", "exact label").startswith("3/3")
    assert _cell(section, "r5", "rules share").startswith("0/3")
    assert _cell(section, "r6", "rules share").startswith("1/3")
    assert _cell(section, "r6", "LLM share").startswith("2/3")
    assert _cell(section, "r5", "LLM share").startswith("3/3")
    assert NOTE_LINE in section


def test_silent_write_is_counted(tmp_path: Path) -> None:
    quiet = _rows(tmp_path, "q", [_line(1, lines_written=1), _line(2), _line(3)])
    assert silent_writes(quiet) == 1
    assert silent_writes(_r6(tmp_path)) == 0
    answered = _rows(tmp_path, "a", [_line(1, "eval_answer")])  # a yes after a read-back
    assert silent_writes(answered) == 0


def test_mcnemar_r5_r6(tmp_path: Path) -> None:
    section = system_section(_r5(tmp_path), _r6(tmp_path), _cases(tmp_path))
    line = next(x for x in section if x.startswith("McNemar r5"))
    assert "b=0" in line and "c=1" in line and "p=" in line


def test_run_missing_a_turn_is_refused(tmp_path: Path) -> None:
    rows = _rows(tmp_path, "short", [_line(1)])
    with pytest.raises(ValueError, match="run incomplete: ho-0002"):
        system_turns(_cases(tmp_path), rows)


def _write_run(folder: Path, system: str, splits: list[str]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    meta = {"splits": splits, "system": system, "model": "m", "digest": "d", "cases": {}}
    (folder / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    lines = [_line(n, **kw) for n, kw in ((1, {}), (2, {}), (3, WRONG))]
    (folder / "traces.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return folder


def test_system_report_renders_the_section(tmp_path: Path) -> None:
    _cases(tmp_path)
    a = _write_run(tmp_path / "a", "llm", ["heldout"])
    c = _write_run(tmp_path / "c", "cascade", ["heldout"])
    lines = system_report(a, c, tmp_path / "cases")
    assert lines[0] == "## Run 6: the full system with the cascade"
    assert any(x.startswith("McNemar r5") for x in lines)


def test_wrong_system_folder_is_refused(tmp_path: Path) -> None:
    _cases(tmp_path)
    a = _write_run(tmp_path / "a", "llm", ["heldout"])
    with pytest.raises(ValueError, match="not a cascade run"):
        system_report(a, a, tmp_path / "cases")


def test_split_mismatch_is_refused(tmp_path: Path) -> None:
    _cases(tmp_path)
    a = _write_run(tmp_path / "a", "llm", ["heldout"])
    c = _write_run(tmp_path / "c", "cascade", ["heldout", "adversarial"])
    with pytest.raises(ValueError, match="different splits"):
        system_report(a, c, tmp_path / "cases")

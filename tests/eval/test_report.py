"""eval.report.build: refusal, NOT RUN, determinism of the output."""

import re
from pathlib import Path

import pytest
from eval.report import Unverified, build


def test_unverified_split_is_refused(tmp_path: Path) -> None:
    (tmp_path / "eval" / "cases").mkdir(parents=True)
    with pytest.raises(Unverified, match="heldout"):
        build(tmp_path / "runs", tmp_path)


def test_unverified_labels_name_the_split(report_root: Path) -> None:
    path = report_root / "eval" / "cases" / "adversarial.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace("mehedi", "nobody"), encoding="utf-8")
    with pytest.raises(Unverified, match="adversarial"):
        build(report_root / "runs", report_root)


def test_missing_runs_print_not_run(report_root: Path) -> None:
    text, numbers = build(report_root / "no-runs", report_root)
    for what in ("eval/runs/cascade", "eval/runs/ablation", "eval/runs/router", "hardware.json"):
        assert f"NOT RUN: {what}" in text
    assert numbers == {}
    assert "0/0" not in text


def test_run_present_produces_headline_and_numbers(report_root: Path) -> None:
    text, numbers = build(report_root / "runs", report_root)
    assert "held-out, full system" in text
    assert numbers["heldout.exact_entry"] == "3/3 (100.0%, 95% CI 43.8-100.0)"


def test_output_is_byte_identical_for_same_input(report_root: Path) -> None:
    assert build(report_root / "runs", report_root) == build(report_root / "runs", report_root)


def test_no_timestamp_in_output(report_root: Path) -> None:
    text, _ = build(report_root / "runs", report_root)
    assert not re.search(r"\d{4}-\d{2}-\d{2}|\d{2}:\d{2}:\d{2}", text)


def test_numbers_json_keys_match_markers_in_report(report_root: Path) -> None:
    text, numbers = build(report_root / "runs", report_root)
    assert numbers
    assert all(value in text for value in numbers.values())


def test_numbers_cover_the_keys_the_design_note_uses(report_root: Path) -> None:
    _, numbers = build(report_root / "runs", report_root)
    for key in ("heldout.wrong_direction", "heldout.silent_writes", "heldout.draft_accuracy"):
        assert key in numbers

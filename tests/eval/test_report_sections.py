"""Report sections on synthetic rows; no real sentence, no real run."""

from eval.metrics import exact_label, rate
from eval.report_rows import CaseRow
from eval.report_sections import (
    AXES,
    accuracy_section,
    comparison_section,
    determinism_section,
    five_axis_section,
    hardware_section,
    safety_section,
    slice_section,
)
from eval.schema import Expectation


def _credit(direction: str = "add_credit") -> Expectation:
    return Expectation("do", direction, 500, "c01", None, None)  # type: ignore[arg-type]


def synthetic_rows(
    n: int, wrong: int = 0, split: str = "heldout", source: str = "blind"
) -> list[CaseRow]:
    """n rows c001..; the first `wrong` have the opposite direction."""
    rows = []
    for i in range(n):
        pred = _credit("add_payment" if i < wrong else "add_credit")
        rows.append(CaseRow(f"c{i + 1:03d}", split, frozenset(), source, _credit(), pred, False))
    return rows


def test_zero_wrong_prints_zero_line_with_bound() -> None:
    text = "\n".join(safety_section(synthetic_rows(40), "heldout"))
    assert "0 of 40" in text
    assert "7.2%" in text


def test_wilson_interval_printed() -> None:
    rows = synthetic_rows(40, wrong=10)
    text = "\n".join(accuracy_section(rows, "heldout"))
    pairs = [(r.pred, r.gold) for r in rows]
    assert rate(pairs, exact_label).cell() in text
    assert "75.0%" in text


def test_slices_are_separate_tables() -> None:
    rows = synthetic_rows(5, split="adversarial") + synthetic_rows(3, split="followups")
    adversarial = "\n".join(slice_section(rows, "adversarial", "Adversarial"))
    followups = "\n".join(slice_section(rows, "followups", "Follow-ups"))
    assert "### Adversarial (n=5)" in adversarial
    assert "### Follow-ups (n=3)" in followups
    assert "n=3" not in adversarial
    assert "n=5" not in followups


def test_missing_input_is_not_run_not_zero() -> None:
    assert hardware_section(None) == ["NOT RUN: hardware.json"]
    assert determinism_section(None) == ["NOT RUN: determinism.json"]
    assert accuracy_section([], "heldout") == ["NOT RUN: no cases"]
    assert safety_section([], "heldout") == ["NOT RUN: no cases"]
    assert "NOT RUN: no cases" in slice_section([], "real_people", "Real people")
    assert not any("0/0" in line for line in accuracy_section([], "heldout"))


def test_mcnemar_counts_discordant_pairs() -> None:
    lines = comparison_section([True, True, False, False], [True, False, True, False], ("a", "b"))
    text = "\n".join(lines)
    assert "(a right, b wrong): 1" in text
    assert "(b right, a wrong): 1" in text
    assert "exact p: 1.0000" in text


def test_five_axis_table_has_five_rows_in_order() -> None:
    lines = five_axis_section({a: f"v-{a}" for a in AXES})
    body = lines[2:]
    assert [row.split(" | ")[0].strip("| ") for row in body] == list(AXES)


def test_five_axis_missing_cell_is_not_run() -> None:
    assert "NOT RUN" in "\n".join(five_axis_section({"Accuracy": "x"}))


def test_hardware_section_prints_percentiles() -> None:
    hw = {"peak_rss_mb": 5687.5, "cold_start_s": 12.34, "warm_ms": [100.0, 200.0, 300.0],
          "sentences": 3, "threads": 6}  # fmt: skip
    text = "\n".join(hardware_section(hw))
    assert "5688 MB" in text
    assert "200 ms" in text

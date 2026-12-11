"""Tests for the ablation tables; every row is synthetic."""

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from eval.ablation_detail import confusion_table, final_table, intent_tables, operations
from eval.ablation_tables import (
    Scored,
    ablation_table,
    direction_table,
    llm_table,
    mcnemar_table,
)
from eval.metrics import CaseFinal
from eval.schema import Expectation
from eval.trace_rows import LlmCall, ProbeRow, TurnRow

GOLD = Expectation("do", "add_credit", 500, "c01", None, None)
WRONG_WAY = replace(GOLD, intent="add_payment")
OFF_AMOUNT = replace(GOLD, amount=600)


def _probe(case_id: str, outcome: str = "valid_first", model_ms: float = 100.0) -> ProbeRow:
    call = LlmCall("first", "valid", True, model_ms, 400, 40)
    return ProbeRow(case_id, "heldout", 0, outcome, {}, {}, (call,))


def _turn(case_id: str, reply: Expectation, **patch: Any) -> TurnRow:
    base = TurnRow(
        "eval_turn",
        case_id,
        "heldout",
        0,
        None,
        0,
        reply,
        "yes_no",
        None,
        False,
        0,
        None,
        None,
        200.0,
        (LlmCall("first", "valid", True, 150.0, 400, 40),),
    )
    return replace(base, **patch)


def scored(
    case_id: str,
    r1: Expectation,
    r5: Expectation,
    directions: Mapping[str, str | None] | None = None,
) -> Scored:
    runs = {"r1": r1, "r2": r1, "r3": r5, "r4": r5, "r5": r5}
    return Scored(
        case_id,
        "heldout",
        "bangla",
        GOLD,
        runs,
        directions or {},
        _probe(case_id),
        _turn(case_id, r5),
    )


def three() -> list[Scored]:
    return [
        scored("ho-0001", GOLD, GOLD),
        scored("ho-0002", WRONG_WAY, GOLD),
        scored("ho-0003", OFF_AMOUNT, OFF_AMOUNT),
    ]


def _row(lines: list[str], label: str) -> str:
    return next(x for x in lines if x.startswith(f"| {label} "))


def test_ablation_numbers_on_a_tiny_run() -> None:
    lines = ablation_table(three())
    assert "1/3" in _row(lines, "r1")
    assert "2/3" in _row(lines, "r5")
    assert _row(lines, "r1").split("|")[-7].strip() == "1"  # wrong-direction drafts


def test_mcnemar_pairs_are_listed() -> None:
    lines = mcnemar_table(three())
    assert [x.split("|")[1].strip() for x in lines[2:]] == [
        "r1 to r2",
        "r2 to r3",
        "r3 to r4",
        "r4 to r5",
        "r1 to r5",
    ]
    assert "| 0 | 1 |" in _row(lines, "r1 to r5")  # b=0, c=1


def test_llm_table_counts_outcomes() -> None:
    rows = three()
    rows[1] = replace(rows[1], probe=_probe("ho-0002", "invalid"))
    text = "\n".join(llm_table(rows))
    assert "valid first try | 2/3" in text
    assert "invalid twice | 1/3" in text
    assert "intent right among valid replies | 2/2" in text


def test_direction_table_counts() -> None:
    golds = [GOLD, replace(GOLD, intent="add_payment"), replace(GOLD, intent="add_payment")]
    values = ["credit", "credit", None]
    rows = [
        replace(scored(f"ho-000{i}", g, g, {"llm_only": v}), gold=g)
        for i, (g, v) in enumerate(zip(golds, values, strict=True))
    ]
    row = _row(direction_table(rows), "llm_only")
    cells = [c.strip() for c in row.split("|")[1:-1]]
    assert cells[1] == "3"
    assert cells[2].startswith("1/3") and cells[3].startswith("1/3")
    assert cells[4] == "1"


def test_final_table_counts() -> None:
    finals = {"heldout": [CaseFinal(True, True, True, 2), CaseFinal(False, True, True, 3)]}
    text = "\n".join(final_table(finals))
    assert "turns per completed entry 2.5" in text
    assert "answers read-backs only" in text


def test_intent_tables_cover_both_runs_and_languages() -> None:
    text = "\n".join(intent_tables(three()))
    assert "macro-F1 r1" in text and "macro-F1 r5" in text
    assert "bangla" in text and "out-of-scope" in text


def test_confusion_table_has_gold_rows_and_predicted_columns() -> None:
    lines = confusion_table(three())
    assert lines[0].startswith("| gold \\ predicted |")
    assert any(x.startswith("| add_credit |") for x in lines)


def test_operations_counts_silent_writes() -> None:
    rows = three()
    silent = replace(rows[0].turn, lines_written=1, was_awaiting=None)
    rows[0] = replace(rows[0], turn=silent)
    text = "\n".join(operations(rows, [r.turn for r in rows]))
    assert "silent writes | 1/3" in text
    assert "## Safety" in text and "## Latency, tokens and budgets" in text


def test_operations_latency_and_share() -> None:
    rows = three()
    rows[2] = replace(rows[2], turn=_turn("ho-0003", OFF_AMOUNT, llm=(), latency_ms=10.0))
    text = "\n".join(operations(rows, [r.turn for r in rows]))
    assert "reached the LLM | 2/3" in text
    assert "mean prompt tokens per call | 400.0" in text


def test_operations_counts_a_write_that_does_not_match_the_label() -> None:
    rows = three()
    read_back = _turn("ho-0003", OFF_AMOUNT)
    wrote = _turn("ho-0003", OFF_AMOUNT, kind="eval_answer", lines_written=1,
                  was_awaiting="yes_no", said_yes=True)  # fmt: skip
    text = "\n".join(operations(rows, [read_back, wrote]))
    assert "silent writes | 0/2" in text
    assert "writes not matching the label | 1/2" in text

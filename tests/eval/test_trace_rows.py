"""Tests for reading ablation traces; fixture lines are synthetic."""

import json
from collections.abc import Mapping
from pathlib import Path

import pytest
from eval.trace_rows import expectation, load_traces

LABEL = {
    "behaviour": "do",
    "intent": "add_credit",
    "amount": 500,
    "customer": "c01",
    "ask_for": None,
    "new_customer_name": None,
}


def _span(name: str = "llm.intent", ms: float = 2.0, **fields: object) -> dict[str, object]:
    return {"name": name, "ms": ms, "fields": fields}


def line(
    kind: str,
    fields: Mapping[str, object],
    spans: list[dict[str, object]] | None = None,
    total_ms: float = 50.0,
) -> str:
    base = {"case_id": "ho-0001", "split": "heldout", "turn": 0}
    record = {
        "trace_id": "t",
        "kind": kind,
        "started_at": "2026-12-11T12:00:00+06:00",
        "total_ms": total_ms,
        "fields": {**base, **fields},
        "spans": spans or [],
    }
    return json.dumps(record, ensure_ascii=False)


def _probe_fields(**patch: object) -> dict[str, object]:
    fields: dict[str, object] = {"llm_outcome": "valid_first"}
    for run in ("r1", "r2", "r3", "r4"):
        fields |= {f"{run}.{k}": v for k, v in LABEL.items()}
    fields["r2.amount"] = 500
    fields |= {
        "dir.llm_only": "credit",
        "dir.lexicon_only": "credit",
        "dir.agree_or_ask": None,
        "dir.lexicon_else_llm": "payment",
    }
    return fields | patch


def _turn_fields(**patch: object) -> dict[str, object]:
    return {
        **LABEL,
        "tier": "llm",
        "guards": "",
        "customer_source": "said",
        "model_failure": None,
        "budget_exceeded": None,
        "awaiting": "yes_no",
        "notice": False,
        "lines_written": 0,
        "was_awaiting": None,
        "said_yes": False,
        **patch,
    }


def _write(tmp_path: Path, lines: list[str]) -> Path:
    path = tmp_path / "traces.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_loads_probe_and_turn_rows(tmp_path: Path) -> None:
    llm = _span(attempt="first", outcome="valid", cached=True, model_ms=900.0, prompt_tokens=120)
    path = _write(
        tmp_path,
        [
            line("eval_probe", _probe_fields(), [llm]),
            line("eval_turn", _turn_fields()),
            line("eval_answer", _turn_fields(answer="yes", answer_no=1, lines_written=1)),
        ],
    )
    probes, turns = load_traces(path)
    assert len(probes) == 1
    assert probes[0].runs["r2"].amount == 500
    assert probes[0].directions["agree_or_ask"] is None
    assert probes[0].llm[0].attempt == "first"
    assert probes[0].llm[0].output_tokens is None
    assert [t.kind for t in turns] == ["eval_turn", "eval_answer"]
    assert turns[0].answer_no == 0 and turns[0].answer is None
    assert turns[1].answer == "yes" and turns[1].lines_written == 1
    assert turns[0].awaiting == "yes_no"


def test_latency_is_recorded_model_time_only(tmp_path: Path) -> None:
    """Replay code time changes every run, so it never enters a figure that must repeat."""
    span = _span(ms=2.0, attempt="first", outcome="timeout", model_ms=3000.0)
    path = _write(tmp_path, [line("eval_turn", _turn_fields(), [span], total_ms=50.0)])
    assert load_traces(path)[1][0].latency_ms == 3000.0


def test_only_llm_intent_spans_become_calls(tmp_path: Path) -> None:
    spans = [_span("router.rules", ms=1.0, pattern="x"), _span(attempt="first", model_ms=5.0)]
    path = _write(tmp_path, [line("eval_turn", _turn_fields(), spans, total_ms=10.0)])
    row = load_traces(path)[1][0]
    assert len(row.llm) == 1
    assert row.latency_ms == 5.0


def test_turn_row_carries_the_reply_tier(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        [line("eval_turn", _turn_fields(tier="rules")), line("eval_turn", _turn_fields(tier=None))],
    )
    assert [t.tier for t in load_traces(path)[1]] == ["rules", None]


def test_warm_up_records_are_skipped(tmp_path: Path) -> None:
    warm = json.dumps({"kind": "llm.warm_up", "total_ms": 9.0, "fields": {}, "spans": []})
    assert load_traces(_write(tmp_path, [warm])) == ([], [])


def _bad_kind() -> str:
    return line("x", {})


def _no_r3() -> str:
    fields = _probe_fields()
    del fields["r3.intent"]
    return line("eval_probe", fields)


@pytest.mark.parametrize(
    "bad",
    [
        "not json",
        _bad_kind(),
        _no_r3(),
        line("eval_probe", _probe_fields(**{"r1.behaviour": "maybe"})),
        line("eval_turn", {k: v for k, v in _turn_fields().items() if k != "lines_written"}),
    ],
)
def test_bad_lines_name_their_number(tmp_path: Path, bad: str) -> None:
    good = line("eval_turn", _turn_fields())
    with pytest.raises(ValueError, match="line 2"):
        load_traces(_write(tmp_path, [good, bad]))


def test_expectation_validates_literals() -> None:
    assert expectation({f"r1.{k}": v for k, v in LABEL.items()}, "r1.").intent == "add_credit"
    with pytest.raises(ValueError, match="amount"):
        expectation({**LABEL, "amount": "500"})
    with pytest.raises(ValueError, match="intent"):
        expectation({**LABEL, "intent": "ask"})
    with pytest.raises(ValueError, match="ask_for"):
        expectation({**LABEL, "ask_for": "nope"})

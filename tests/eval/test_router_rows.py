"""Router probe trace rows: field checks, span sums and line-numbered errors."""

import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from eval.router_rows import load_router_traces

FIELDS = {
    "case_id": "ho-0001", "split": "heldout", "turn": 0,
    "rules.outcome": "abstained", "rules.intent": None, "rules.pattern": None,
    "rules.reason": "no_match", "llm.outcome": "valid_first", "llm.intent": "balance",
}  # fmt: skip


def span(ms: float, prompt: int | None, out: int | None, **extra: object) -> dict[str, object]:
    fields = {"model_ms": ms, "prompt_tokens": prompt, "output_tokens": out, **extra}
    return {"name": "llm.intent", "ms": ms, "fields": fields}


def trace(path: Path, *records: dict[str, object]) -> Path:
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    return path


def record(
    fields: dict[str, object] | None = None, spans: Sequence[object] | None = None, **top: object
) -> dict[str, object]:
    base = {"kind": "router_probe", "fields": fields or FIELDS, "spans": spans or []}
    return base | top


def test_loads_rows_and_sums_llm_spans(tmp_path: Path) -> None:
    spans = [span(3000, 40, 20), span(2500, 41, 20)]
    [row] = load_router_traces(trace(tmp_path / "t.jsonl", record(spans=spans)))
    assert (row.case_id, row.split, row.turn) == ("ho-0001", "heldout", 0)
    assert (row.rules_outcome, row.llm_outcome, row.llm_intent) == (
        "abstained",
        "valid_first",
        "balance",
    )
    assert row.llm_ms == 5500.0
    assert row.llm_tokens == 121


def test_null_tokens_count_as_zero(tmp_path: Path) -> None:
    [row] = load_router_traces(trace(tmp_path / "t.jsonl", record(spans=[span(900, None, None)])))
    assert (row.llm_ms, row.llm_tokens) == (900.0, 0)


def test_retrieved_spans_are_not_the_fixed_arm(tmp_path: Path) -> None:
    spans = [span(3000, 40, 20), span(7000, 90, 20, examples="retrieved")]
    [row] = load_router_traces(trace(tmp_path / "t.jsonl", record(spans=spans)))
    assert (row.llm_ms, row.llm_tokens) == (3000.0, 60)


def test_other_spans_are_ignored(tmp_path: Path) -> None:
    other = {"name": "router.rules", "ms": 1.0, "fields": {}}
    [row] = load_router_traces(trace(tmp_path / "t.jsonl", record(spans=[other])))
    assert row.llm_ms == 0.0


def _without(key: str) -> dict[str, object]:
    return {k: v for k, v in FIELDS.items() if k != key}


BAD = {
    "not_json": "{oops",
    "other_kind": json.dumps(record(kind="eval_turn")),
    "no_rules_outcome": json.dumps(record(_without("rules.outcome"))),
    "llm_outcome_maybe": json.dumps(record(FIELDS | {"llm.outcome": "maybe"})),
    "rules_intent_unclear": json.dumps(record(FIELDS | {"rules.intent": "unclear"})),
    "turn_not_int": json.dumps(record(FIELDS | {"turn": "0"})),
}


@pytest.mark.parametrize("text", BAD.values(), ids=BAD.keys())
def test_bad_lines_name_their_number(tmp_path: Path, text: str) -> None:
    good = json.dumps(record())
    path = tmp_path / "t.jsonl"
    path.write_text(f"{good}\n{text}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 2"):
        load_router_traces(path)

"""Determinism comparer: two fresh record runs must agree."""

import json
from pathlib import Path

import pytest
from eval.determinism import SameCache, check_sources, compare, run_fields, summary


def _case(**over: str) -> dict[str, str]:
    base = {"model": "m1", "behaviour": "do", "intent": "add_credit", "amount": "500",
            "direction": "credit", "customer": "c01"}  # fmt: skip
    base["final"] = "do|add_credit|500|c01|None"
    return base | over


def test_identical_runs_have_no_differences() -> None:
    run = {"c001.0": _case(), "c002.0": _case(amount="70")}
    assert compare(run, dict(run)) == []


def test_one_changed_amount_is_reported_with_id_and_field() -> None:
    first = {"c001.0": _case(), "c002.0": _case()}
    second = {"c001.0": _case(), "c002.0": _case(amount="50")}
    [diff] = compare(first, second)
    assert (diff.case_id, diff.field, diff.first, diff.second) == ("c002.0", "amount", "500", "50")


def test_extra_case_in_one_run_is_a_difference() -> None:
    [diff] = compare({"c001.0": _case()}, {"c001.0": _case(), "c002.0": _case()})
    assert (diff.case_id, diff.field) == ("c002.0", "case")


def test_same_cache_twice_is_refused_as_a_check(tmp_path: Path) -> None:
    cache = tmp_path / "a.jsonl"
    cache.write_text("{}\n", encoding="utf-8")
    with pytest.raises(SameCache):
        check_sources(cache, tmp_path / "." / "a.jsonl")
    check_sources(cache, tmp_path / "b.jsonl")


def _write_run(folder: Path, cached: bool, sentence: str = "SECRET SENTENCE") -> Path:
    folder.mkdir()
    fields = {"case_id": "c001", "split": "train", "turn": 0, "behaviour": "do",
              "intent": "add_credit", "amount": 500, "customer": "c01", "ask_for": None,
              "new_customer_name": None, "awaiting": None, "was_awaiting": None,
              "said_yes": False, "lines_written": 0, "model_failure": None,
              "budget_exceeded": None, "tier": "llm", "text": sentence}  # fmt: skip
    call = {"attempt": "first", "outcome": "valid", "cached": cached, "model_ms": 4000.0,
            "prompt_tokens": 10, "output_tokens": 5}  # fmt: skip
    span = {"name": "llm.intent", "ms": 5.0, "fields": call}
    record = {"kind": "eval_turn", "fields": fields, "total_ms": 4010.0, "spans": [span]}
    (folder / "traces.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
    return folder


def test_run_with_cached_replies_is_not_a_fresh_record(tmp_path: Path) -> None:
    with pytest.raises(SameCache, match="from a cache"):
        run_fields(_write_run(tmp_path / "a", cached=True))


def test_output_has_no_sentence_text(tmp_path: Path) -> None:
    first = run_fields(_write_run(tmp_path / "a", cached=False))
    second = run_fields(_write_run(tmp_path / "b", cached=False, sentence="OTHER"))
    result = summary(first, second, "full")
    assert result["cases"] == 1
    assert result["identical"] == 1
    assert "SECRET" not in json.dumps(result)

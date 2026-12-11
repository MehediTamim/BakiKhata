"""The router probe over fakes only: rules and LLM answers per labelled turn, no model call.
Every record must hold case ids and labels, never the sentence."""

import json
from pathlib import Path

from eval.router_rows import load_router_traces

from bakikhata.application.errors import ModelTimedOut
from bakikhata.application.ports import Attempt
from bakikhata.domain.language.normalize import normalize
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.response_cache import (
    CachedChat,
    ResponseCache,
    cache_key,
)
from bakikhata.infrastructure.tracing.jsonl_tracer import JsonlTracer
from bakikhata.interface.router_eval.probe import RouterBench, probe_splits
from tests.infrastructure.ollama.sentence_chat import SentenceChat
from tests.interface.router_eval.cases_dir import CLOCK, VALID, intent_model, make_cases

RULED = normalize("করিম ভাই ৫০০ টাকার বাকি নিল")
OPEN = normalize("করিম পাঁচশো টাকা বাকি নিল")


def records(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def probe(
    tmp_path: Path, answers: dict[str, object], cases: list[list[str]]
) -> tuple[Path, SentenceChat]:
    chat = SentenceChat(answers)  # type: ignore[arg-type]
    traces = tmp_path / "traces.jsonl"
    tracer = JsonlTracer(traces, CLOCK)
    cache = CachedChat(ResponseCache(tmp_path / "cache.jsonl", "m", "d"), chat)
    bench = RouterBench(intent_model(cache, tracer), tracer)
    probe_splits(make_cases(tmp_path / "cases", "heldout", cases), ["heldout"], bench)
    return traces, chat


def span_names(record: dict[str, object]) -> list[str]:
    spans = record["spans"]
    assert isinstance(spans, list)
    return [s["name"] for s in spans]


def test_rules_and_llm_are_recorded_per_turn(tmp_path: Path) -> None:
    traces, _ = probe(
        tmp_path, {RULED: VALID, OPEN: VALID}, [[RULED.replace("500", "৫০০")], [OPEN]]
    )
    first, second = records(traces)
    assert first["kind"] == "router_probe"
    assert first["fields"] == {
        "case_id": "ho-0001", "split": "heldout", "turn": 0,
        "rules.outcome": "answered", "rules.intent": "add_credit",
        "rules.pattern": "credit.took.bn", "rules.reason": None,
        "llm.outcome": "valid_first", "llm.intent": "add_credit",
    }  # fmt: skip
    assert second["fields"]["rules.reason"] == "no_match"  # type: ignore[index]
    assert span_names(first) == ["router.rules", "llm.intent"]
    assert span_names(second) == ["router.rules", "llm.intent"]


def test_invalid_first_then_valid_retry(tmp_path: Path) -> None:
    traces, chat = probe(tmp_path, {OPEN: ["not json", VALID]}, [[OPEN]])
    (record,) = records(traces)
    assert record["fields"]["llm.outcome"] == "valid_retry"  # type: ignore[index]
    assert span_names(record).count("llm.intent") == 2
    assert chat.calls == 2


def test_timeout_is_recorded_and_not_retried(tmp_path: Path) -> None:
    traces, chat = probe(tmp_path, {OPEN: ModelTimedOut("slow")}, [[OPEN]])
    (record,) = records(traces)
    fields = record["fields"]
    assert (fields["llm.outcome"], fields["llm.intent"]) == ("timeout", None)  # type: ignore[index]
    assert span_names(record).count("llm.intent") == 1
    assert chat.calls == 1


def test_probe_body_equals_the_ablation_body(tmp_path: Path) -> None:
    _, chat = probe(tmp_path, {OPEN: VALID}, [[OPEN]])
    model = intent_model(chat, JsonlTracer(tmp_path / "x.jsonl", CLOCK))
    expected = model.body(OPEN, Attempt.FIRST)
    assert chat.bodies == [expected]
    assert cache_key("d", chat.bodies[0]) == cache_key("d", expected)
    assert expected["options"] == OllamaOptions().model_options()


def test_multi_turn_cases_are_skipped_and_counted(tmp_path: Path) -> None:
    tracer = JsonlTracer(tmp_path / "t.jsonl", CLOCK)
    cases = make_cases(tmp_path / "cases", "heldout", [[OPEN, OPEN]])
    counts = probe_splits(cases, ["heldout"], RouterBench(None, tracer))
    assert counts.skipped_multi_turn == {"heldout": 1}
    assert counts.cases == {"heldout": 0}
    assert not (tmp_path / "t.jsonl").exists()


def test_traces_hold_no_sentence_text(tmp_path: Path) -> None:
    traces, _ = probe(tmp_path, {RULED: VALID, OPEN: VALID}, [[RULED], [OPEN]])
    text = traces.read_text(encoding="utf-8")
    assert "করিম" not in text
    assert "বাকি" not in text


def test_probe_traces_parse_in_the_router_scorer(tmp_path: Path) -> None:
    traces, _ = probe(tmp_path, {RULED: VALID, OPEN: VALID}, [[RULED], [OPEN]])
    first, second = load_router_traces(traces)
    assert (first.case_id, first.rules_outcome, first.rules_pattern) == (
        "ho-0001", "answered", "credit.took.bn",
    )  # fmt: skip
    assert (second.rules_reason, second.llm_intent, second.llm_ms) == (
        "no_match",
        "add_credit",
        3000.0,
    )
    assert second.llm_tokens == 60


def test_replay_without_a_model_marks_the_llm_skipped(tmp_path: Path) -> None:
    tracer = JsonlTracer(tmp_path / "t.jsonl", CLOCK)
    cases = make_cases(tmp_path / "cases", "heldout", [[OPEN]])
    probe_splits(cases, ["heldout"], RouterBench(None, tracer))
    (record,) = records(tmp_path / "t.jsonl")
    assert record["fields"]["llm.outcome"] == "skipped"  # type: ignore[index]

"""trace_out: trace records as the /api/traces JSON, with the summary over the same window."""

from collections.abc import Mapping
from datetime import datetime, timedelta, timezone

from bakikhata.application.ports import SpanRecord, TraceRecord, TraceValue
from bakikhata.interface.api.trace_view import trace_out

T0 = datetime(2026, 12, 11, 12, 0, tzinfo=timezone(timedelta(hours=6)))


def _record(
    kind: str = "messages",
    fields: Mapping[str, TraceValue] | None = None,
    spans: tuple[SpanRecord, ...] = (),
    total_ms: float = 10.0,
) -> TraceRecord:
    noted = {"outcome": "do"} if fields is None else fields
    return TraceRecord("id", kind, T0, total_ms, noted, spans)


def _llm(ms: float, outcome: str = "valid", cached: bool = False) -> SpanRecord:
    return SpanRecord("llm.intent", ms, {"outcome": outcome, "cached": cached})


def test_a_record_view_without_text_or_turn_has_both_null_and_the_agreed_fields() -> None:
    record = _record(
        fields={
            "outcome": "do",
            "elapsed_ms": 420,
            "tier": "T2",
            "intent": "add_credit",
            "text_chars": 17,
            "guards": "amount_guard",
        },
        spans=(SpanRecord("router.rules", 1.0, {"outcome": "abstained"}), _llm(300.0, cached=True)),
    )
    [view] = trace_out([record]).records
    dump = view.model_dump()
    path, spans = dump.pop("path"), dump.pop("spans")
    assert dump == {
        "id": "id",
        "time": T0.isoformat(),
        "route": "messages",
        "tier": "T2",
        "stages": ["router.rules", "llm.intent"],
        "intent": "add_credit",
        "latency_ms": 420.0,
        "llm": {"count": 1, "ms": 300.0, "cached": 1},
        "outcome": "do",
        "failures": [],
        "budget_exceeded": False,
        "text_chars": 17,
        "text": None,
        "turn": None,
        "source": None,
    }
    assert spans == [{"name": "llm.intent", "ms": 300.0, "cached": True, "ok": True}]
    assert {"stage", "name", "status", "detail"} == set(path[0])


def test_latency_falls_back_to_total_ms_and_missing_fields_are_null() -> None:
    [view] = trace_out([_record(fields={}, total_ms=12.5)]).records
    assert (view.latency_ms, view.tier, view.intent, view.outcome, view.text_chars) == (
        12.5,
        None,
        None,
        None,
        None,
    )


def test_failures_collect_model_failure_error_bad_llm_spans_and_error_outcomes() -> None:
    record = _record(
        fields={"outcome": "busy", "model_failure": "llm_timeout", "error": "ModelBusy"},
        spans=(_llm(5.0, "timeout"), _llm(6.0, "valid")),
    )
    [view] = trace_out([record]).records
    assert view.failures == ["llm_timeout", "ModelBusy", "busy"]  # span failure is deduplicated
    assert view.budget_exceeded is True  # llm_timeout is a budget name


def test_a_behaviour_outcome_is_not_a_failure_and_no_budget() -> None:
    [view] = trace_out([_record(fields={"outcome": "refuse"})]).records
    assert view.failures == []
    assert view.budget_exceeded is False


def test_summary_counts_percentiles_and_groups() -> None:
    records = [
        _record("messages", {"tier": "T1", "elapsed_ms": 10, "outcome": "do"}),
        _record(
            "voice",
            {"tier": "T2", "elapsed_ms": 100, "outcome": "ask", "model_failure": "llm_calls"},
            (_llm(50.0, cached=True), _llm(40.0)),
        ),
        _record("messages", {"elapsed_ms": 30, "outcome": "ask"}),
        _record("messages", {"elapsed_ms": 20, "outcome": "ask", "model_failure": "llm_calls"}),
    ]
    summary = trace_out(records).summary
    assert summary.count == 4
    assert (summary.p50_ms, summary.p95_ms) == (20.0, 100.0)
    assert summary.by_route == {"messages": 3, "voice": 1}
    assert summary.by_tier == {"T1": 1, "T2": 1, "none": 2}
    assert summary.failures == {"llm_calls": 2}
    assert (summary.llm_calls, summary.cache_hits) == (2, 1)


def test_an_empty_window_has_a_zero_summary_and_null_percentiles() -> None:
    out = trace_out([])
    assert out.records == []
    assert out.summary.model_dump() == {
        "count": 0,
        "p50_ms": None,
        "p95_ms": None,
        "by_route": {},
        "by_tier": {},
        "failures": {},
        "llm_calls": 0,
        "cache_hits": 0,
        "guards_fired": {},
        "steps_skipped": 0,
        "rules_vs_llm": {"rules": 0, "llm": 0, "neither": 0},
    }


def test_spans_list_only_the_llm_calls_with_their_ok_flag() -> None:
    record = _record(spans=(SpanRecord("router.rules", 1.0, {}), _llm(9.0, "invalid"), _llm(4.0)))
    [view] = trace_out([record]).records
    assert [(s.name, s.ms, s.cached, s.ok) for s in view.spans] == [
        ("llm.intent", 9.0, False, False),
        ("llm.intent", 4.0, False, True),
    ]


def test_summary_counts_fired_guards_skipped_steps_and_who_decided() -> None:
    rules = SpanRecord("router.rules", 1.0, {"outcome": "answered", "pattern": "p"})
    records = [
        _record(
            fields={"outcome": "ask", "tier": "rules", "guards": "ask:one_entry"}, spans=(rules,)
        ),
        _record(fields={"outcome": "refuse", "guards": "refuse:over_limit"}, spans=(_llm(5.0),)),
        _record(fields={"outcome": "busy"}),
    ]
    out = trace_out(records)
    assert out.summary.guards_fired == {"two_amounts": 1, "credit_limit": 1}
    assert out.summary.rules_vs_llm == {"rules": 1, "llm": 1, "neither": 1}
    assert out.summary.steps_skipped == sum(
        1 for r in out.records for step in r.path if step.status == "skipped"
    )
    assert out.summary.steps_skipped > 0


def test_a_line_without_any_new_fields_still_gets_a_path_and_an_id() -> None:
    [view] = trace_out([_record(fields={"outcome": "do", "tier": "llm", "guards": ""})]).records
    assert view.id == "id"
    assert len(view.path) > 15

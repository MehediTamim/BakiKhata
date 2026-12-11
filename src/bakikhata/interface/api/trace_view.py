"""Trace records as the /api/traces JSON. The trace holds no message text or
transcript, so neither can appear here; phone numbers were masked when it was written."""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from typing import Final

from bakikhata.application.decision_facts import LLM_SPAN
from bakikhata.application.decision_path import decision_path
from bakikhata.application.guard_catalogue import GUARD_NAMES
from bakikhata.application.ports import SpanRecord, TraceRecord, TraceValue
from bakikhata.application.reply_trace import BUDGET_NAMES
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.interface.api.schemas import (
    LlmCallsOut,
    SpanOut,
    StepOut,
    TraceRecordOut,
    TracesOut,
    TraceSummaryOut,
)

_BEHAVIOURS: Final = frozenset(b.value for b in Behaviour)


def trace_out(records: Sequence[TraceRecord]) -> TracesOut:
    views = [_view(record) for record in records]
    return TracesOut(records=views, summary=_summary(views))


def _text(value: TraceValue) -> str | None:
    return value if isinstance(value, str) and value else None


def _view(record: TraceRecord) -> TraceRecordOut:
    fields = record.fields
    llm = [s for s in record.spans if s.name == LLM_SPAN]
    elapsed = fields.get("elapsed_ms")
    chars = fields.get("text_chars")
    failures = _failures(record, llm)
    return TraceRecordOut(
        id=record.trace_id,
        time=record.started_at.isoformat(),
        route=record.kind,
        tier=_text(fields.get("tier")),
        stages=[s.name for s in record.spans],
        intent=_text(fields.get("intent")),
        latency_ms=float(elapsed)
        if isinstance(elapsed, int | float) and not isinstance(elapsed, bool)
        else record.total_ms,
        llm=LlmCallsOut(
            count=len(llm),
            ms=round(sum(s.ms for s in llm), 1),
            cached=sum(1 for s in llm if s.fields.get("cached") is True),
        ),
        outcome=_text(fields.get("outcome")),
        failures=failures,
        budget_exceeded=any(f in BUDGET_NAMES.values() for f in failures),
        text=_text(fields.get("text")),
        turn=_text(fields.get("turn")),
        source=_text(fields.get("source")),
        text_chars=chars if isinstance(chars, int) and not isinstance(chars, bool) else None,
        path=[StepOut(**asdict(s)) for s in decision_path(fields, record.spans, record.kind)],
        spans=[_span(s) for s in llm],
    )


def _span(span: SpanRecord) -> SpanOut:
    return SpanOut(
        name=span.name,
        ms=span.ms,
        cached=span.fields.get("cached") is True,
        ok=span.fields.get("outcome") == "valid",
    )


def _failures(record: TraceRecord, llm: list[SpanRecord]) -> list[str]:
    fields = record.fields
    found = [
        _text(fields.get("model_failure")),
        _text(fields.get("error")),
        *(f"llm_{o}" for s in llm if (o := _text(s.fields.get("outcome"))) not in (None, "valid")),
    ]
    outcome = _text(fields.get("outcome"))
    if outcome is not None and outcome not in _BEHAVIOURS:
        found.append(outcome)
    return list(dict.fromkeys(f for f in found if f is not None))


def _summary(views: list[TraceRecordOut]) -> TraceSummaryOut:
    latencies = sorted(v.latency_ms for v in views)
    return TraceSummaryOut(
        count=len(views),
        p50_ms=_nearest_rank(latencies, 50),
        p95_ms=_nearest_rank(latencies, 95),
        by_route=dict(Counter(v.route for v in views)),
        by_tier=dict(Counter(v.tier or "none" for v in views)),
        failures=dict(Counter(f for v in views for f in v.failures)),
        llm_calls=sum(v.llm.count for v in views),
        cache_hits=sum(v.llm.cached for v in views),
        guards_fired=_guards_fired(views),
        steps_skipped=sum(1 for v in views for s in v.path if s.status == "skipped"),
        rules_vs_llm=_who_decided(views),
    )


def _guards_fired(views: list[TraceRecordOut]) -> dict[str, int]:
    fired = (s.name for v in views for s in v.path if s.status == "fired" and s.name in GUARD_NAMES)
    return dict(Counter(fired))


def _who_decided(views: list[TraceRecordOut]) -> dict[str, int]:
    """A turn is decided by the rules tier, by the model, or by neither (error, answer, ask)."""
    used = [{s.name for s in v.path if s.status == "used"} for v in views]
    return {
        "rules": sum("rules_tier" in names for names in used),
        "llm": sum("llm_tier" in names for names in used),
        "neither": sum(not names & {"rules_tier", "llm_tier"} for names in used),
    }


def _nearest_rank(sorted_values: list[float], percent: int) -> float | None:
    if not sorted_values:
        return None
    return sorted_values[max(math.ceil(percent / 100 * len(sorted_values)), 1) - 1]

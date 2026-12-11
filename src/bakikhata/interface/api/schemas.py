"""The JSON the page speaks: request and response models, validated at the edge.
Every model forbids unknown fields so a typo fails loudly."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MessageIn(_Strict):
    text: str = Field(max_length=2_000)  # the edge's clean_text applies the real limit
    turn: str | None = Field(default=None, max_length=64)  # sent only by a tap button
    source: Literal["text", "voice"] = "text"  # "voice": the mic's transcript, sent with Send


class WhyOut(_Strict):
    tier: str | None
    guards: list[str]
    customer_source: str | None
    model_failure: str | None
    elapsed_ms: int


class ReplyOut(_Strict):
    behaviour: Literal["do", "ask", "decline", "refuse", "handoff"]
    text: str
    choices: list[str]  # tap buttons, the default first
    turn: str
    heard: str | None = None  # the transcript, voice only
    notice: str | None = None
    why: WhyOut


class ErrorOut(_Strict):
    # busy | warming | stale_tap | text_empty | text_too_long | audio_rejected | voice_off |
    # write_failed | khata_damaged | khata_unreadable | bad_request | slow_down | internal
    error: str
    text: str
    detail: str | None = None


class LineOut(_Strict):
    id: str
    at: str  # ISO 8601 in the shop zone, e.g. "2026-12-11T12:05:00+06:00"
    customer: str
    name: str
    kind: Literal["credit", "payment", "reversal", "customer_added"]
    amount: int | None
    reverses: str | None
    source: str | None


class KhataOut(_Strict):
    lines: list[LineOut]  # newest first
    notice: str | None
    last_line_id: str | None


class CustomerOut(_Strict):
    id: str
    name: str
    category: Literal["regular", "new", "blocked"]
    limit: int
    outstanding: int
    near_limit: bool


class ComponentOut(_Strict):
    name: str
    readiness: Literal["warming", "ready", "offline"]
    hint: str | None


class HealthOut(_Strict):
    components: list[ComponentOut]


class LlmCallsOut(_Strict):
    count: int
    ms: float
    cached: int


class StepOut(_Strict):
    stage: str
    name: str
    status: Literal["used", "fired", "passed", "blocked", "skipped"]
    detail: str


class SpanOut(_Strict):
    name: str
    ms: float
    cached: bool
    ok: bool


class TraceRecordOut(_Strict):
    id: str
    time: str
    route: str
    tier: str | None
    stages: list[str]  # the span names the turn passed through, in order
    intent: str | None
    latency_ms: float
    llm: LlmCallsOut
    outcome: str | None
    failures: list[str]
    budget_exceeded: bool
    text_chars: int | None
    text: str | None  # the message, phone-masked and capped; only when BAKIKHATA_TRACE_TEXT is on
    turn: str | None  # the turn id the reply carried to the page, to join a trace to its message
    source: str | None  # "text" (typed) or "voice" (spoken); None for older records
    path: list[StepOut]  # the whole decision path, in pipeline order
    spans: list[SpanOut]  # the model calls of this request


class TraceSummaryOut(_Strict):
    count: int
    p50_ms: float | None
    p95_ms: float | None
    by_route: dict[str, int]
    by_tier: dict[str, int]
    failures: dict[str, int]
    llm_calls: int
    cache_hits: int
    guards_fired: dict[str, int]
    steps_skipped: int
    rules_vs_llm: dict[str, int]  # which tier decided: rules, llm or neither


class TracesOut(_Strict):
    records: list[TraceRecordOut]  # newest first
    summary: TraceSummaryOut

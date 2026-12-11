"""The Tracer contract every tracer meets: the in-memory fake and the JSON-lines adapter.
Each new tracer appends its factory to TRACERS; each test reads through last() only."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from bakikhata.application.ports import Tracer
from bakikhata.infrastructure.tracing.jsonl_tracer import JsonlTracer
from tests.fakes.clock import FixedClock
from tests.fakes.tracer import RecordingTracer

NOON = datetime(2026, 12, 11, 12, tzinfo=ZoneInfo("Asia/Dhaka"))

TRACERS: list[Callable[[Path], Tracer]] = [
    lambda _: RecordingTracer(),
    lambda tmp: JsonlTracer(tmp / "traces.jsonl", FixedClock(NOON)),
]


@pytest.fixture(params=TRACERS)
def tracer(request: pytest.FixtureRequest, tmp_path: Path) -> Tracer:
    factory: Callable[[Path], Tracer] = request.param
    return factory(tmp_path)


def test_request_collects_its_fields_and_spans(tracer: Tracer) -> None:
    with tracer.request("message") as req:
        req.note(behaviour="do")
        with tracer.span("llm.intent") as span:
            span.note(output_tokens=12)
    record = tracer.last()
    assert record is not None
    assert record.kind == "message"
    assert dict(record.fields) == {"behaviour": "do"}
    assert [s.name for s in record.spans] == ["llm.intent"]
    assert dict(record.spans[0].fields) == {"output_tokens": 12}
    assert record.total_ms >= record.spans[0].ms >= 0


def test_later_note_replaces_earlier(tracer: Tracer) -> None:
    with tracer.request("message") as req:
        req.note(behaviour="ask")
        req.note(behaviour="do")
    record = tracer.last()
    assert record is not None
    assert dict(record.fields) == {"behaviour": "do"}


def test_span_outside_a_request_is_its_own_record(tracer: Tracer) -> None:
    with tracer.span("llm.warm_up") as span:
        span.note(ready=True)
    record = tracer.last()
    assert record is not None
    assert record.kind == "llm.warm_up"
    assert [s.name for s in record.spans] == ["llm.warm_up"]


def test_exception_is_noted_and_reraised(tracer: Tracer) -> None:
    with (
        pytest.raises(ValueError, match="boom"),
        tracer.request("message"),
        tracer.span("llm.intent"),
    ):
        raise ValueError("boom")
    record = tracer.last()
    assert record is not None
    assert record.fields["error"] == "ValueError"
    assert record.spans[0].fields["error"] == "ValueError"


def test_nested_request_is_refused(tracer: Tracer) -> None:
    with tracer.request("message"), pytest.raises(RuntimeError):  # noqa: SIM117 - order matters
        with tracer.request("voice"):
            pass


def test_nothing_recorded_yet_is_none(tracer: Tracer) -> None:
    assert tracer.last() is None


def test_recording_tracer_is_a_tracer() -> None:
    tracer: Tracer = RecordingTracer()
    assert tracer.last() is None

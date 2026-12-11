"""JsonlTracer: one JSON line per request, phone masking, no failed request from a lost line.
The contract tests in tests/application cover the shared Tracer semantics."""

import json
import threading
from pathlib import Path

import pytest

from bakikhata.infrastructure.tracing.jsonl_tracer import JsonlTracer
from bakikhata.infrastructure.tracing.phone_mask import mask
from tests.application.test_tracer_contract import NOON
from tests.fakes.clock import FixedClock

KEYS = {"trace_id", "kind", "started_at", "total_ms", "fields", "spans"}


def _tracer(path: Path) -> JsonlTracer:
    return JsonlTracer(path, FixedClock(NOON))


def _lines(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_one_json_line_per_request(tmp_path: Path) -> None:
    path = tmp_path / "t" / "traces.jsonl"
    tracer = _tracer(path)
    for kind in ("message", "voice"):
        with tracer.request(kind) as req:
            req.note(label="বাকি ৫০০")
            with tracer.span("llm.intent") as span:
                span.note(tokens=3)
    raw = path.read_text(encoding="utf-8")
    assert "\\u" not in raw
    assert "বাকি ৫০০" in raw
    rows = _lines(path)
    assert len(rows) == 2
    assert all(set(row) == KEYS for row in rows)
    assert rows[0]["started_at"] == "2026-12-11T12:00:00+06:00"
    spans = rows[0]["spans"]
    assert isinstance(spans, list)
    assert set(spans[0]) == {"name", "ms", "fields"}


PHONES = [
    "01712048417",
    "+8801712048417",
    "8801712048417",
    "01712-048417",
    "+880 1712 048417",
    "+880-1712-048417",
    "০১৭১২-০৪৮৪১৭",
    "০১৭১২০৪৮৪১৭",
    "+৮৮০১৭১২০৪৮৪১৭",
    "০১7১২048417",
]
NOT_PHONES = ["500", "20000", "৫০০০", "2026-12-11", "12345678", "017120484170", "1712048417"]


@pytest.mark.parametrize("raw", PHONES)
def test_every_phone_form_is_masked(raw: str) -> None:
    assert mask(raw) == "<phone>"
    assert mask(f"call {raw} now") == "call <phone> now"


@pytest.mark.parametrize("raw", NOT_PHONES)
def test_amounts_dates_and_short_runs_stay(raw: str) -> None:
    assert mask(raw) == raw


@pytest.mark.parametrize(
    ("raw", "masked"),
    [
        ("01712048417", "<phone>"),
        ("+880 1712 048417", "<phone>"),
        ("call 01712048417 now", "call <phone> now"),
        ("500", "500"),
    ],
)
def test_phone_numbers_are_masked(tmp_path: Path, raw: str, masked: str) -> None:
    path = tmp_path / "traces.jsonl"
    tracer = _tracer(path)
    with tracer.request("message") as req:
        req.note(label=raw)
        with tracer.span("s") as span:
            span.note(label=raw)
    record = tracer.last()
    assert record is not None
    assert record.fields["label"] == masked
    assert record.spans[0].fields["label"] == masked
    row = _lines(path)[0]
    assert row["fields"] == {"label": masked}
    assert raw not in path.read_text(encoding="utf-8") or raw == masked


def test_non_strings_pass_through_masking(tmp_path: Path) -> None:
    tracer = _tracer(tmp_path / "traces.jsonl")
    with tracer.request("m") as req:
        req.note(n=1, f=1.5, b=True, none=None)
    record = tracer.last()
    assert record is not None
    assert dict(record.fields) == {"n": 1, "f": 1.5, "b": True, "none": None}


def test_write_failure_never_fails_the_request(tmp_path: Path) -> None:
    tracer = _tracer(tmp_path)  # a directory: the append raises IsADirectoryError
    with tracer.request("message") as req:
        req.note(a=1)
    assert tracer.dropped == 1
    record = tracer.last()
    assert record is not None
    assert dict(record.fields) == {"a": 1}


def test_threads_keep_their_own_request(tmp_path: Path) -> None:
    path = tmp_path / "traces.jsonl"
    tracer = _tracer(path)
    barrier = threading.Barrier(2)

    def work(name: str) -> None:
        with tracer.request(name):
            barrier.wait(timeout=5)
            with tracer.span(name):
                barrier.wait(timeout=5)

    threads = [threading.Thread(target=work, args=(n,)) for n in ("a", "b")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    rows = _lines(path)
    assert len(rows) == 2
    for row in rows:
        spans = row["spans"]
        assert isinstance(spans, list)
        assert [s["name"] for s in spans] == [row["kind"]]


def test_appends_to_an_existing_file(tmp_path: Path) -> None:
    path = tmp_path / "traces.jsonl"
    for _ in range(2):
        with _tracer(path).request("m"):
            pass
    assert len(_lines(path)) == 2


def test_encode_failure_is_dropped_not_raised(tmp_path: Path) -> None:
    tracer = _tracer(tmp_path / "traces.jsonl")
    with tracer.request("m") as req:
        req.note(label="\ud800")
    assert tracer.dropped == 1
    assert tracer.last() is not None


def test_encode_failure_does_not_hide_the_original_exception(tmp_path: Path) -> None:
    tracer = _tracer(tmp_path / "traces.jsonl")
    with pytest.raises(KeyError), tracer.request("m") as req:
        req.note(label="\ud800")
        raise KeyError("original")
    assert tracer.dropped == 1

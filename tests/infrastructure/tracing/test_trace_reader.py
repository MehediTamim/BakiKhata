"""read_recent: newest trace records from the JSONL file; a missing file or torn line is fine."""

from pathlib import Path

from bakikhata.infrastructure.tracing.jsonl_tracer import JsonlTracer
from bakikhata.infrastructure.tracing.trace_reader import read_recent
from tests.application.test_tracer_contract import NOON
from tests.fakes.clock import FixedClock


def _write(path: Path, kinds: list[str]) -> None:
    tracer = JsonlTracer(path, FixedClock(NOON))
    for index, kind in enumerate(kinds):
        with tracer.request(kind) as req:
            req.note(n=index, phone="01712345678")
            with tracer.span("llm.intent") as span:
                span.note(cached=False, model_ms=5.5)


def test_missing_file_reads_as_no_records(tmp_path: Path) -> None:
    assert read_recent(tmp_path / "none.jsonl", 10) == ()


def test_newest_first_and_limited(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    _write(path, ["messages", "voice", "messages"])
    records = read_recent(path, 2)
    assert [r.fields["n"] for r in records] == [2, 1]
    assert records[0].spans[0].name == "llm.intent"
    assert records[0].spans[0].fields == {"cached": False, "model_ms": 5.5}
    assert records[0].started_at == NOON


def test_kinds_filter_applies_before_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    _write(path, ["messages", "llm.warm_up", "llm.warm_up"])
    records = read_recent(path, 1, kinds=("messages", "voice"))
    assert [r.kind for r in records] == ["messages"]


def test_phone_stays_masked(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    _write(path, ["messages"])
    assert read_recent(path, 1)[0].fields["phone"] == "<phone>"


def test_torn_and_garbled_lines_are_skipped(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    _write(path, ["messages"])
    good = path.read_text(encoding="utf-8")
    bad = '{"trace_id":"x","kind":"voice"\nnot json\n[1,2]\n{"kind":"v"}\n'
    path.write_text(good + bad + good.splitlines()[0][:40], encoding="utf-8")
    assert [r.kind for r in read_recent(path, 10)] == ["messages"]


def test_invalid_utf8_does_not_raise(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    _write(path, ["messages"])
    path.write_bytes(path.read_bytes() + b"\xff\xfe\n")
    assert len(read_recent(path, 10)) == 1


def test_unreadable_path_reads_as_no_records(tmp_path: Path) -> None:
    assert read_recent(tmp_path, 10) == ()  # a directory

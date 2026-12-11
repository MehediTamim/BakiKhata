"""A Tracer that keeps records in memory, with the port's semantics and no file or masking.
Tests are single-threaded, so the open request is a plain attribute."""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from bakikhata.application.ports import Clock, SpanRecord, TraceRecord, TraceValue

_DEFAULT_START = datetime(2026, 12, 11, 12, 0, tzinfo=timezone(timedelta(hours=6)))


class _Notes:
    """The Span a `with` block gets: fields noted so far, later values winning."""

    def __init__(self) -> None:
        self.fields: dict[str, TraceValue] = {}

    def note(self, **fields: TraceValue) -> None:
        self.fields.update(fields)


class _Open:
    def __init__(self, kind: str, started_at: datetime) -> None:
        self.kind = kind
        self.started_at = started_at
        self.notes = _Notes()
        self.spans: list[SpanRecord] = []
        self.began = time.perf_counter()


class RecordingTracer:
    def __init__(self, clock: Clock | None = None) -> None:
        self._clock = clock
        self._open: _Open | None = None
        self.records: list[TraceRecord] = []

    @contextmanager
    def request(self, kind: str) -> Iterator[_Notes]:
        if self._open is not None:
            raise RuntimeError("a request is already open")
        opened = _Open(kind, self._started_at())
        self._open = opened
        try:
            yield from _noting_errors(opened.notes)
        finally:
            self._open = None
            self.records.append(_finished(opened, f"t{len(self.records) + 1:04d}"))

    @contextmanager
    def span(self, name: str) -> Iterator[_Notes]:
        if self._open is None:
            # Outside a request the span is its own one-span record of kind `name`.
            with self.request(name), self.span(name) as notes:
                yield notes
            return
        owner = self._open
        notes = _Notes()
        began = time.perf_counter()
        try:
            yield from _noting_errors(notes)
        finally:
            owner.spans.append(SpanRecord(name, _ms_since(began), dict(notes.fields)))

    def last(self) -> TraceRecord | None:
        return self.records[-1] if self.records else None

    def _started_at(self) -> datetime:
        return self._clock.now() if self._clock is not None else _DEFAULT_START


def _finished(opened: _Open, trace_id: str) -> TraceRecord:
    fields = dict(opened.notes.fields)
    total = _ms_since(opened.began)
    return TraceRecord(trace_id, opened.kind, opened.started_at, total, fields, tuple(opened.spans))


def _noting_errors(notes: _Notes) -> Iterator[_Notes]:
    try:
        yield notes
    except Exception as error:
        notes.note(error=type(error).__name__)
        raise


def _ms_since(began: float) -> float:
    return (time.perf_counter() - began) * 1000.0

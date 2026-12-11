"""Tracer adapter that appends one JSON line per finished request to a file.
The open request sits in a ContextVar (one per tracer, so keep tracers long-lived), so threads never
share one. A line that cannot be built or written is counted, never raised. A span that closes after
its request ended is lost: it is appended to a list the record already copied."""

import json
import threading
import time
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from bakikhata.application.ports import Clock, SpanRecord, TraceRecord, TraceValue
from bakikhata.infrastructure.tracing.phone_mask import mask


class _Notes:
    """The Span a `with` block gets: fields noted so far, later values winning."""

    def __init__(self) -> None:
        self.fields: dict[str, TraceValue] = {}

    def note(self, **fields: TraceValue) -> None:
        self.fields.update(fields)


@dataclass(slots=True)
class _Open:
    kind: str
    started_at: datetime
    notes: _Notes = field(default_factory=_Notes)
    spans: list[SpanRecord] = field(default_factory=list)
    began: float = field(default_factory=time.perf_counter)


class JsonlTracer:
    def __init__(self, path: Path, clock: Clock) -> None:
        self._path = path
        self._clock = clock
        self._open: ContextVar[_Open | None] = ContextVar(f"trace-{id(self)}", default=None)
        self._lock = threading.Lock()
        self._last: TraceRecord | None = None
        self.dropped = 0

    @contextmanager
    def request(self, kind: str) -> Iterator[_Notes]:
        if self._open.get() is not None:
            raise RuntimeError("a request is already open")
        opened = _Open(kind, self._clock.now())
        token = self._open.set(opened)
        try:
            yield from _noting_errors(opened.notes)
        finally:
            self._open.reset(token)
            self._finish(opened)

    @contextmanager
    def span(self, name: str) -> Iterator[_Notes]:
        owner = self._open.get()
        if owner is None:
            # Outside a request the span is its own one-span record of kind `name`.
            with self.request(name), self.span(name) as notes:
                yield notes
            return
        notes = _Notes()
        began = time.perf_counter()
        try:
            yield from _noting_errors(notes)
        finally:
            owner.spans.append(SpanRecord(name, _ms(began), _masked(notes.fields)))

    def last(self) -> TraceRecord | None:
        with self._lock:
            return self._last

    def _finish(self, opened: _Open) -> None:
        record = TraceRecord(
            uuid.uuid4().hex,
            opened.kind,
            opened.started_at,
            _ms(opened.began),
            _masked(opened.notes.fields),
            tuple(opened.spans),
        )
        with self._lock:
            self._last = record
            self._append(record)

    def _append(self, record: TraceRecord) -> None:
        # A trace must never fail the request it describes, nor hide its exception: count the
        # lost line instead. ValueError covers a lone surrogate (UnicodeError) and json errors.
        try:
            text = json.dumps(_as_json(record), ensure_ascii=False, separators=(",", ":"))
            data = (text + "\n").encode("utf-8")
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("ab") as handle:
                handle.write(data)
        except (OSError, ValueError):
            self.dropped += 1


def _noting_errors(notes: _Notes) -> Iterator[_Notes]:
    try:
        yield notes
    except Exception as error:
        notes.note(error=type(error).__name__)
        raise


def _masked(fields: Mapping[str, TraceValue]) -> dict[str, TraceValue]:
    return {key: mask(value) for key, value in fields.items()}


def _ms(began: float) -> float:
    return round((time.perf_counter() - began) * 1000.0, 1)


def _as_json(record: TraceRecord) -> dict[str, object]:
    return {
        "trace_id": record.trace_id,
        "kind": record.kind,
        "started_at": record.started_at.isoformat(),
        "total_ms": record.total_ms,
        "fields": dict(record.fields),
        "spans": [{"name": s.name, "ms": s.ms, "fields": dict(s.fields)} for s in record.spans],
    }

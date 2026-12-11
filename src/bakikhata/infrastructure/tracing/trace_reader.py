"""Reads the newest records back from the JSONL trace file. Read-only: a missing or unreadable
file is no records, and a torn or garbled line is skipped, never raised."""

import json
from collections import deque
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from bakikhata.application.ports import SpanRecord, TraceRecord, TraceValue


def read_recent(
    path: Path, limit: int, kinds: tuple[str, ...] | None = None
) -> tuple[TraceRecord, ...]:
    """The last `limit` records of the given kinds (all kinds when None), newest first."""
    newest: deque[TraceRecord] = deque(maxlen=max(limit, 0))
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                record = _parse(line)
                if record is not None and (kinds is None or record.kind in kinds):
                    newest.append(record)
    except OSError:
        return ()
    return tuple(reversed(newest))


def _parse(line: str) -> TraceRecord | None:
    try:
        raw = json.loads(line)
        return TraceRecord(
            str(raw["trace_id"]),
            str(raw["kind"]),
            datetime.fromisoformat(raw["started_at"]),
            float(raw["total_ms"]),
            _fields(raw["fields"]),
            tuple(
                SpanRecord(str(s["name"]), float(s["ms"]), _fields(s["fields"]))
                for s in raw["spans"]
            ),
        )
    except (ValueError, KeyError, TypeError):
        return None  # includes json.JSONDecodeError


def _fields(value: object) -> Mapping[str, TraceValue]:
    if not isinstance(value, dict):
        raise TypeError("fields must be an object")
    return value

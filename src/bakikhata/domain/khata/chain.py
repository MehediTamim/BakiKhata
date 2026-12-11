"""The hash chain: one canonical text per line and a SHA-256 link to the line before.
The storage adapter writes exactly canonical(line), so a hand edit breaks the next link."""

import dataclasses
import hashlib
import json
from collections.abc import Sequence
from datetime import datetime
from enum import Enum

from bakikhata.domain.khata.entry import Entry, Line
from bakikhata.domain.money import Taka

GENESIS = "0" * 64


def _plain(value: object) -> object:
    match value:
        case datetime():
            if value.utcoffset() is None:
                raise ValueError("a khata time needs a timezone")
            return value.isoformat()
        case Enum():
            return value.value
        case Taka():
            return value.value
        case _:
            return value


def canonical(line: Line) -> str:
    """Sorted keys, raw Bangla, no spaces: the same line always gives the same bytes."""
    fields = {f.name: _plain(getattr(line, f.name)) for f in dataclasses.fields(line)}
    fields["type"] = "entry" if isinstance(line, Entry) else "customer_added"
    return json.dumps(fields, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def link(prev_hash: str, line_text: str) -> str:
    return hashlib.sha256(f"{prev_hash}\n{line_text}".encode()).hexdigest()


def tail_hash(lines: Sequence[Line]) -> str:
    """The prev_hash the next line must carry."""
    if not lines:
        return GENESIS
    return link(lines[-1].prev_hash, canonical(lines[-1]))


def first_broken(lines: Sequence[Line]) -> int | None:
    """Index of the first line whose content no longer matches the chain, else None.

    A line is only vouched for by the next line's prev_hash, so an edit to the last line
    goes unseen here; a mismatch at line i names line i-1, whose content changed.
    """
    expected = GENESIS
    for index, line in enumerate(lines):
        if line.prev_hash != expected:
            return max(index - 1, 0)
        expected = link(line.prev_hash, canonical(line))
    return None

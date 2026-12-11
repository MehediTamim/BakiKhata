"""Encode and decode one stored khata row; the text is always domain canonical().
Anything that is not exactly what canonical() would write is refused, so hand edits show."""

import json
from datetime import datetime
from typing import Any

from bakikhata.application.errors import KhataCorrupted, KhataWriteFailed
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.chain import canonical
from bakikhata.domain.khata.entry import CustomerAdded, Entry, EntryId, EntryKind, Line, Tier
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka

_ENTRY_KEYS = frozenset(
    {
        "id", "at", "customer", "kind", "amount", "draft_id",
        "raw_input", "source", "reverses", "confidence", "tier", "prev_hash",
    }
)  # fmt: skip
_CUSTOMER_KEYS = frozenset({"id", "at", "customer", "name", "category", "draft_id", "prev_hash"})


def encode(line: Line) -> str:
    """canonical(line); ValueError unless it is valid UTF-8 and decodes back equal to line."""
    text = canonical(line)
    text.encode()  # a lone surrogate raises UnicodeEncodeError, a ValueError
    if decode(text) != line:  # an int or NaN confidence would not read back equal
        raise ValueError("line would not read back")
    return text


def encode_all(lines: tuple[Line, ...]) -> tuple[str, ...]:
    """Every row as it will be stored, refused before any store is touched if it won't load."""
    try:
        return tuple(encode(line) for line in lines)
    except ValueError as error:  # UnicodeEncodeError is a ValueError too
        raise KhataWriteFailed("line would not read back") from error


def verified(lines: tuple[Line, ...]) -> Khata:
    khata = Khata(lines=lines)
    broken = khata.verify_chain()
    if broken is not None:
        raise KhataCorrupted(broken + 1, "chain")
    return khata


def decode_rows(data: bytes) -> tuple[Line, ...]:
    """Complete rows only (empty or ending in a newline); KhataCorrupted(n, "unreadable")."""
    if not data:
        return ()
    lines: list[Line] = []
    for number, raw in enumerate(data[:-1].split(b"\n"), start=1):
        try:
            lines.append(decode(raw.decode("utf-8")))
        except ValueError as error:  # UnicodeDecodeError is a ValueError too
            raise KhataCorrupted(number, "unreadable") from error
    return tuple(lines)


def decode(text: str) -> Line:
    """Raises ValueError for any row that canonical(decode(text)) would not reproduce."""
    try:
        line = _build(json.loads(text))
    except (TypeError, KeyError, AttributeError, RecursionError) as error:
        raise ValueError(f"not a khata row: {error!r}") from error
    if canonical(line) != text:
        raise ValueError("row is not in canonical form")
    return line


def _build(raw: Any) -> Line:
    if not isinstance(raw, dict):
        raise ValueError("a khata row is a JSON object")
    kind = raw.pop("type", None)
    if kind == "entry" and raw.keys() == _ENTRY_KEYS:
        return _entry(raw)
    if kind == "customer_added" and raw.keys() == _CUSTOMER_KEYS:
        return _customer_added(raw)
    raise ValueError(f"unknown row type or keys: {kind!r}")


def _text(raw: dict[str, Any], key: str) -> str:
    value = raw[key]
    if not isinstance(value, str):
        raise ValueError(f"{key} must be text")
    return value


def _time(raw: dict[str, Any]) -> datetime:
    at = datetime.fromisoformat(_text(raw, "at"))
    if at.utcoffset() is None:
        raise ValueError("a khata time needs a timezone")
    return at


def _optional(raw: dict[str, Any], key: str) -> str | None:
    return None if raw[key] is None else _text(raw, key)


def _confidence(raw: dict[str, Any]) -> float | None:
    value = raw["confidence"]
    if value is None:
        return None
    if type(value) is not float:
        raise ValueError("confidence must be a float")
    return value


def _entry(raw: dict[str, Any]) -> Entry:
    tier = _optional(raw, "tier")
    reverses = _optional(raw, "reverses")
    return Entry(
        id=EntryId(_text(raw, "id")),
        at=_time(raw),
        customer=CustomerId(_text(raw, "customer")),
        kind=EntryKind(_text(raw, "kind")),
        amount=Taka(raw["amount"]),
        draft_id=_text(raw, "draft_id"),
        raw_input=_text(raw, "raw_input"),
        source=_text(raw, "source"),
        reverses=None if reverses is None else EntryId(reverses),
        confidence=_confidence(raw),
        tier=None if tier is None else Tier(tier),
        prev_hash=_text(raw, "prev_hash"),
    )


def _customer_added(raw: dict[str, Any]) -> CustomerAdded:
    return CustomerAdded(
        id=EntryId(_text(raw, "id")),
        at=_time(raw),
        customer=CustomerId(_text(raw, "customer")),
        name=_text(raw, "name"),
        category=Category(_text(raw, "category")),
        draft_id=_text(raw, "draft_id"),
        prev_hash=_text(raw, "prev_hash"),
    )

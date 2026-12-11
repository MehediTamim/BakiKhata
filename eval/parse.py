"""Parse one raw eval JSON object into a typed Case; structural errors name a field only.
A bad line never leaks its text: only a well-formed id is echoed back."""

import json
from collections.abc import Mapping
from typing import Any

from eval.rules import CaseError
from eval.schema import (
    ASK_FORS,
    BEHAVIOURS,
    CASE_ID,
    CATEGORIES,
    DEFAULT_NOW,
    INTENTS,
    LANGUAGES,
    SOURCES,
    Case,
    Customer,
    Expectation,
    Seed,
    SeedEntry,
    Turn,
)

__all__ = ["parse_line", "parse_shop"]
_S, _I = (str,), (int,)


class _FieldError(Exception):
    """A structural problem in one raw object; args[0] is the field name, never text."""


def _get(
    raw: Mapping[str, Any], key: str, kind: tuple[type, ...] | frozenset[str], dflt: Any = ...
) -> Any:
    """Read one typed field; a frozenset `kind` means a closed set of allowed strings."""
    value = raw.get(key, dflt)
    if value is ...:
        raise _FieldError(key)
    if value is None and key in raw and dflt is ...:
        raise _FieldError(key)
    if value is not None and not _fits(value, kind):
        raise _FieldError(key)
    return value


def _fits(value: Any, kind: tuple[type, ...] | frozenset[str]) -> bool:
    if isinstance(kind, frozenset):
        return isinstance(value, str) and value in kind
    return isinstance(value, kind) and not isinstance(value, bool)


def _customer(raw: Mapping[str, Any]) -> Customer:
    return Customer(
        _get(raw, "id", _S),
        _get(raw, "name_bn", _S),
        _get(raw, "name_latin", _S),
        _get(raw, "nickname_bn", _S, None),
        _get(raw, "nickname_latin", _S, None),
        _get(raw, "phone", _S),
        _get(raw, "category", CATEGORIES),
        _get(raw, "opening_balance", _I),
    )


def _expect(raw: Mapping[str, Any] | None) -> Expectation | None:
    if raw is None:
        return None
    return Expectation(
        _get(raw, "behaviour", BEHAVIOURS),
        _get(raw, "intent", INTENTS, None),
        _get(raw, "amount", _I, None),
        _get(raw, "customer", _S, None),
        _get(raw, "ask_for", ASK_FORS, None),
        _get(raw, "new_customer_name", _S, None),
    )


def _items(raw: Mapping[str, Any], key: str, dflt: Any = ...) -> list[Mapping[str, Any]]:
    """A list field whose elements must all be objects; a stray string never reaches .get."""
    items = _get(raw, key, (list,), dflt)
    if not all(isinstance(item, dict) for item in items):
        raise _FieldError(key)
    return items  # type: ignore[no-any-return]


def _turns(raw: Mapping[str, Any]) -> tuple[Turn, ...]:
    if "turns" not in raw:
        return (Turn(_get(raw, "say", _S), 0, _expect(_get(raw, "expect", (dict,), None))),)
    return tuple(
        Turn(
            _get(t, "say", _S), _get(t, "after_s", _I, 0), _expect(_get(t, "expect", (dict,), None))
        )
        for t in _items(raw, "turns")
    )


def _seed(raw: Mapping[str, Any]) -> Seed:
    entries = tuple(
        SeedEntry(
            _get(e, "customer", _S),
            _get(e, "kind", frozenset({"credit", "payment"})),
            _get(e, "amount", _I),
            _get(e, "ago_s", _I),
        )
        for e in _items(raw, "today", [])
    )
    extra = tuple(_customer(c) for c in _items(raw, "extra_customers", []))
    balances = _get(raw, "balances", (dict,), None)
    if balances is not None and not all(_fits(v, _I) for v in balances.values()):
        raise _FieldError("balances")
    return Seed(balances, entries, extra)


def _tags(raw: Mapping[str, Any]) -> frozenset[str]:
    tags = _get(raw, "tags", (list,))
    if not all(isinstance(t, str) for t in tags):
        raise _FieldError("tags")
    return frozenset(tags)


def _case(raw: Mapping[str, Any]) -> Case:
    return Case(
        _get(raw, "id", _S),
        _turns(raw),
        _get(raw, "language", LANGUAGES),
        _tags(raw),
        _get(raw, "group_id", _S),
        _get(raw, "source", SOURCES),
        _get(raw, "verified_by", _S, None),
        _seed(_get(raw, "seed", (dict,), {})),
        _get(raw, "twin_of", _S, None),
        _get(raw, "now", _S, DEFAULT_NOW),
        _get(raw, "variant_of", _S, None),
        _get(raw, "note", _S, None),
    )


def parse_shop(text: str) -> tuple[Customer, ...]:
    """shop.json text to customers; a CaseError("shop", field) on any problem."""
    try:
        return tuple(_customer(c) for c in json.loads(text))
    except (ValueError, TypeError, _FieldError) as err:
        field = str(err.args[0]) if isinstance(err, _FieldError) else "json"
        raise CaseError("shop", field) from None


def parse_line(text: str) -> Case:
    try:
        raw = json.loads(text)
        if not isinstance(raw, dict):
            raise ValueError
    except ValueError:
        raise CaseError("?", "json") from None
    try:
        return _case(raw)
    except _FieldError as bad:
        # only a well-formed id is echoed; any other value could carry input text
        case_id = raw["id"] if isinstance(raw.get("id"), str) and CASE_ID.match(raw["id"]) else "?"
        raise CaseError(case_id, str(bad.args[0])) from None

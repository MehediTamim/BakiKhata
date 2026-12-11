"""Read the shop's customer roster (the eval/cases/shop.json shape) into Customers.
opening_balance is eval-only and ignored here."""

import json
from pathlib import Path
from typing import Any

from bakikhata.domain.customers.customer import Customer, CustomerId, InvalidName, Name
from bakikhata.domain.khata.policy import Category


def load_roster(path: Path, max_name_chars: int) -> tuple[Customer, ...]:
    """ValueError("roster <path>: ...") for any unreadable, malformed or duplicate entry."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:  # bad JSON and bad UTF-8 are ValueErrors
        raise ValueError(f"roster {path}: {error}") from error
    if not isinstance(rows, list):
        raise ValueError(f"roster {path}: expected a list of customers")
    customers: list[Customer] = []
    seen: set[str] = set()
    for row in rows:
        try:
            customer = _customer(row, max_name_chars)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"roster {path}: {_label(row)}: {error!r}") from error
        if customer.id in seen:
            raise ValueError(f"roster {path}: customer {customer.id}: duplicate id")
        seen.add(customer.id)
        customers.append(customer)
    return tuple(customers)


def _label(row: Any) -> str:
    ident = row.get("id") if isinstance(row, dict) else None
    return f"customer {ident}" if isinstance(ident, str) and ident else "an entry without an id"


def _text(row: dict[str, Any], key: str, *, nullable: bool = False) -> str | None:
    value = row[key]
    if isinstance(value, str) and (value or nullable):
        return value
    if value is None and nullable:
        return None
    raise ValueError(f"{key} must be {'text or null' if nullable else 'non-empty text'}")


def _customer(row: dict[str, Any], max_name_chars: int) -> Customer:
    name = Name.parse(row["name_bn"], max_name_chars)
    if isinstance(name, InvalidName):
        raise ValueError(f"invalid name ({name.reason})")
    latin = (_text(row, "name_latin"), _text(row, "nickname_latin", nullable=True))
    return Customer(
        id=CustomerId(str(_text(row, "id"))),
        name=name,
        spellings=tuple(spelling for spelling in latin if spelling),
        nickname=_text(row, "nickname_bn", nullable=True),
        phone=_text(row, "phone", nullable=True),
        category=Category(row["category"]),
    )

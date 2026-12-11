"""Label sheet columns and the cell readers apply uses; a bad cell names its field only.
Read-only columns help the owner judge a row; apply never reads them."""

import re
from decimal import Decimal, InvalidOperation
from typing import Any

LABELS = ("behaviour", "intent", "amount", "customer", "ask_for", "new_customer_name")
READ_ONLY = ("after_s", "context", "customer_name", "balance")
COLUMNS = (
    "id", "say", "after_s", "context", "behaviour", "intent", "amount", "customer",
    "customer_name", "balance", "ask_for", "new_customer_name", "language", "tags",
    "natural", "ok", "note",
)  # fmt: skip
EDITABLE = tuple(c for c in COLUMNS if c not in READ_ONLY)
OK_YES = frozenset({"y", "yes", "true", "1"})
OK_NO = frozenset({"", "n", "no", "false", "0"})
OK_DROP = "drop"
NATURAL_NO = OK_NO - {""}
# 1,000 / 10,000 / 1,00,000 (lakh grouping) / 1,000,000; any digit script
_GROUPED = re.compile(r"\d{1,3}(?:,\d{2,3})*,\d{3}(?:\.\d+)?")


class BadCellError(Exception):
    """A CSV cell that cannot become a label; args[0] is the field name."""


def ok_value(row: dict[str, str]) -> str:
    return row["ok"].strip().lower()


def natural_value(row: dict[str, str]) -> str:
    return row["natural"].strip().lower()


def cell_problems(row: dict[str, str]) -> list[str]:
    """Fields whose value is outside its closed set, checked before any case is touched."""
    bad = [] if ok_value(row) in OK_YES | OK_NO | {OK_DROP} else ["ok"]
    return bad if natural_value(row) in OK_YES | OK_NO else [*bad, "natural"]


def amount(text: str) -> int | None:
    if not text:
        return None
    if "," in text:
        if not _GROUPED.fullmatch(text):
            raise BadCellError("amount")
        text = text.replace(",", "")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise BadCellError("amount") from None
    if not value.is_finite() or value != value.to_integral_value():
        raise BadCellError("amount")
    return int(value)


def label(row: dict[str, str]) -> dict[str, Any]:
    cells: dict[str, Any] = {k: row[k].strip() or None for k in LABELS}
    cells["amount"] = amount(row["amount"].strip())
    return cells

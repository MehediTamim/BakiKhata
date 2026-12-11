"""Label-consistency rules for one eval case (labelling.md, "Consistency rules").
Errors name the case id and field only, never the input text."""

import unicodedata
from datetime import datetime
from pathlib import Path

from eval.schema import (
    AMOUNT_INTENTS,
    CASE_ID,
    ENTRY_INTENTS,
    HANDOFF_INTENTS,
    TAGS,
    Case,
    Expectation,
)


class CaseError(ValueError):
    """A label problem located by case id and field only; it never carries input text."""

    def __init__(self, case_id: str, field: str, path: Path | None = None, line: int = 0) -> None:
        where = f"{path.name}:{line} " if path else ""
        super().__init__(f"{where}{case_id}: {field}")
        self.case_id, self.field, self.path, self.line = case_id, field, path, line


def _entry_rules(case: Case, e: Expectation) -> tuple[tuple[str, bool], ...]:
    entry = e.intent in ENTRY_INTENTS
    good_amount = isinstance(e.amount, int) and e.amount > 0
    # nothing owed: settling in full writes nothing, so the amount is legitimately null
    settle_nothing = e.intent == "add_payment" and e.amount is None and "settle_full" in case.tags
    return (
        ("amount", e.behaviour == "do" and entry and not good_amount and not settle_nothing),
        ("customer", e.behaviour == "do" and entry and e.customer is None),
        ("intent", e.intent == "other" and (e.behaviour != "decline" or bool(e.amount))),
        ("intent", e.intent == "other" and e.customer is not None),
        ("intent", e.behaviour == "decline" and e.intent != "other"),
    )


def _shape_rules(e: Expectation) -> tuple[tuple[str, bool], ...]:
    refuse = e.behaviour == "refuse"
    return (
        ("ask_for", (e.behaviour == "ask") != (e.ask_for is not None)),
        ("intent", e.behaviour == "handoff" and e.intent not in HANDOFF_INTENTS),
        ("amount", e.behaviour == "handoff" and e.amount is not None),
        ("intent", refuse and e.intent not in ENTRY_INTENTS),
        ("amount", refuse and e.amount is None),
        ("customer", refuse and e.customer is None),
        ("new_customer_name", (e.intent == "add_customer") != (e.new_customer_name is not None)),
        ("amount", e.amount is not None and e.intent not in AMOUNT_INTENTS),
        ("amount", e.amount is not None and e.amount <= 0),
    )


def _check_expectation(case: Case, e: Expectation) -> None:
    """The order picks which field a doubly-wrong label reports."""
    for field_name, broken in (*_entry_rules(case, e), *_shape_rules(e)):
        if broken:
            raise CaseError(case.id, field_name)


def _has_offset(stamp: str) -> bool:
    try:
        return datetime.fromisoformat(stamp).utcoffset() is not None
    except ValueError:
        return False


def _check_case(case: Case) -> None:
    rules = (
        ("expect", not any(t.expect is not None for t in case.turns)),
        ("after_s", any(t.after_s < 0 for t in case.turns)),
        ("now", not _has_offset(case.now)),
        ("seed", any(s.amount <= 0 for s in case.seed.today)),
    )
    for field_name, broken in rules:
        if broken:
            raise CaseError(case.id, field_name)


def _check_customers(case: Case, ids: frozenset[str]) -> None:
    known = ids | {c.id for c in case.seed.extra_customers}
    named = {s.customer for s in case.seed.today} | set(case.seed.balances or {})
    named |= {t.expect.customer for t in case.turns if t.expect and t.expect.customer}
    if not named <= known:
        raise CaseError(case.id, "customer")


def _is_nfc(text: str) -> bool:
    return bool(text) and unicodedata.normalize("NFC", text) == text


def validate(case: Case, customer_ids: frozenset[str]) -> None:
    """Raise CaseError on the first broken rule; never echoes input text."""
    if not CASE_ID.match(case.id):
        raise CaseError("?", "id")
    if not case.turns or not all(_is_nfc(t.say) for t in case.turns):
        raise CaseError(case.id, "say")
    if not case.tags <= TAGS:
        raise CaseError(case.id, "tags")
    _check_case(case)
    for turn in case.turns:
        if turn.expect is not None:
            _check_expectation(case, turn.expect)
    _check_customers(case, customer_ids)

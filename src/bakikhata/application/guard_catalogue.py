"""The guard catalogue, read from the guards package so it cannot drift from the code, and the
traced label each guard leaves when it fires."""

import pkgutil
from collections.abc import Mapping
from typing import Final

from bakikhata.domain.conversation import guards

# Pipeline order. A module added to the guards package but missing here still appears, last.
_GUARD_ORDER: Final = (
    "future_tense", "direction_agreement", "two_amounts", "per_unit", "required_fields",
    "new_customer", "past_date", "amount_cap", "credit_limit", "duplicate", "overpayment",
    "entry_check",
)  # fmt: skip
OUTSIDE_LIST: Final = frozenset({"result", "scope", "speech_confidence"})


def _package_guards() -> tuple[str, ...]:
    found = {m.name for m in pkgutil.iter_modules(guards.__path__)} - {"result"}
    ordered = [name for name in _GUARD_ORDER if name in found]
    return (*ordered, *sorted(found - set(ordered) - OUTSIDE_LIST), "scope", "speech_confidence")


GUARD_NAMES: Final = _package_guards()

# The traced label of a fired guard (describe() in the domain) and the guard that makes it.
# ask:direction and ask:intent are also asked by required_fields; the lexicon guards come first.
FIRED_BY: Final[Mapping[str, str]] = {
    "decline": "scope",
    "refuse:over_cap": "amount_cap",
    "refuse:over_limit": "credit_limit",
    "refuse:blocked": "credit_limit",
    "confirm:confirm_date": "past_date",
    "confirm:confirm_duplicate": "duplicate",
    "confirm:confirm_overpayment": "overpayment",
    "ask:one_entry": "two_amounts",
    "ask:total": "per_unit",
    "ask:full_name": "new_customer",
    "ask:category": "new_customer",
    "ask:direction": "direction_agreement",
    "ask:intent": "future_tense",
    "ask:amount": "required_fields",
}

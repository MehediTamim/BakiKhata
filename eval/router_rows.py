"""Router probe traces as typed rows; every error names the 1-based line, never a value.
Stdlib only; a row holds no sentence, so a report built from rows cannot leak text."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from eval.schema import INTENTS

ROUTER_INTENTS: Final = INTENTS | {"unclear"}
_RULES_OUTCOMES: Final = frozenset({"answered", "abstained"})
_LLM_OUTCOMES: Final = frozenset({"valid_first", "valid_retry", "invalid", "timeout", "skipped"})
_REASONS: Final = frozenset({"no_match", "several", "direction"})
# key, allowed values (None: any string), null allowed
Field = tuple[str, frozenset[str] | None, bool]
_FIELDS: Final[tuple[Field, ...]] = (
    ("rules.outcome", _RULES_OUTCOMES, False),
    ("rules.intent", INTENTS, True),
    ("rules.pattern", None, True),
    ("rules.reason", _REASONS, True),
    ("llm.outcome", _LLM_OUTCOMES, False),
    ("llm.intent", ROUTER_INTENTS, True),
)


@dataclass(frozen=True, slots=True)
class RouterRow:
    case_id: str
    split: str
    turn: int
    rules_outcome: str
    rules_intent: str | None
    rules_pattern: str | None
    rules_reason: str | None
    llm_outcome: str
    llm_intent: str | None
    llm_ms: float  # model_ms summed over llm.intent spans of the fixed arm
    llm_tokens: int  # prompt plus output tokens over the same spans


def _bad(number: int, what: str) -> ValueError:
    return ValueError(f"line {number}: {what}")


def _value(fields: Mapping[str, object], spec: Field, number: int) -> str | None:
    key, allowed, nullable = spec
    if key not in fields:
        raise _bad(number, f"missing {key}")
    value = fields[key]
    if value is None and nullable:
        return None
    if not isinstance(value, str) or (allowed is not None and value not in allowed):
        raise _bad(number, f"bad {key}")
    return value


def _number(value: object, number: int) -> float:
    if value is None:
        return 0.0
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise _bad(number, "span value is not a number")
    return float(value)


def _llm_cost(spans: list[object], number: int) -> tuple[float, int]:
    ms, tokens = 0.0, 0.0
    for span in spans:
        if not isinstance(span, dict) or span.get("name") != "llm.intent":
            continue
        fields = span.get("fields")
        if not isinstance(fields, dict) or "examples" in fields:
            continue
        ms += _number(fields.get("model_ms"), number)
        tokens += _number(fields.get("prompt_tokens"), number)
        tokens += _number(fields.get("output_tokens"), number)
    return ms, int(tokens)


def _row(record: object, number: int) -> RouterRow:
    if not isinstance(record, dict) or record.get("kind") != "router_probe":
        raise _bad(number, "not a router_probe record")
    fields, spans = record.get("fields"), record.get("spans")
    if not isinstance(fields, dict) or not isinstance(spans, list):
        raise _bad(number, "fields or spans missing")
    case_id = _value(fields, ("case_id", None, False), number)
    split = _value(fields, ("split", None, False), number)
    turn = fields.get("turn")
    if case_id is None or split is None or isinstance(turn, bool) or not isinstance(turn, int):
        raise _bad(number, "bad case_id, split or turn")
    got = [_value(fields, spec, number) for spec in _FIELDS]
    ms, tokens = _llm_cost(spans, number)
    outcome, intent, pattern, reason, llm_outcome, llm_intent = got
    return RouterRow(
        case_id,
        split,
        turn,
        str(outcome),
        intent,
        pattern,
        reason,
        str(llm_outcome),
        llm_intent,
        ms,
        tokens,
    )


def load_router_traces(path: Path) -> list[RouterRow]:
    rows: list[RouterRow] = []
    with path.open(encoding="utf-8") as handle:
        for number, text in enumerate(handle, start=1):
            if not text.strip():
                continue
            try:
                record = json.loads(text)
            except json.JSONDecodeError:
                raise _bad(number, "not JSON") from None
            rows.append(_row(record, number))
    return rows

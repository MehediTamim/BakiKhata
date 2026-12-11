"""Typed rows read back from an ablation traces.jsonl.
Stdlib only; a bad line stops the load with its 1-based number, so a bad run never scores."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, TypeVar, cast

from eval.schema import ASK_FORS, BEHAVIOURS, INTENTS, AskFor, Behaviour, Expectation, Intent

RUNS: Final = ("r1", "r2", "r3", "r4")
POLICIES: Final = ("llm_only", "lexicon_only", "agree_or_ask", "lexicon_else_llm")
_OUTCOMES: Final = frozenset({"valid_first", "valid_retry", "invalid", "timeout"})
_DIRECTIONS: Final = frozenset({"credit", "payment"})
_TURN_KINDS: Final = frozenset({"eval_turn", "eval_answer"})


@dataclass(frozen=True, slots=True)
class LlmCall:
    attempt: str
    outcome: str
    cached: bool | None
    model_ms: float
    prompt_tokens: int | None
    output_tokens: int | None


@dataclass(frozen=True, slots=True)
class ProbeRow:
    case_id: str
    split: str
    turn: int
    outcome: str
    runs: Mapping[str, Expectation]
    directions: Mapping[str, str | None]
    llm: tuple[LlmCall, ...]


@dataclass(frozen=True, slots=True)
class TurnRow:
    kind: str
    case_id: str
    split: str
    turn: int
    answer: str | None
    answer_no: int
    reply: Expectation
    awaiting: str | None
    was_awaiting: str | None
    said_yes: bool
    lines_written: int
    model_failure: str | None
    budget_exceeded: str | None
    latency_ms: float
    llm: tuple[LlmCall, ...]
    tier: str | None = None  # which reader produced the draft (rules, llm, ...)


_T = TypeVar("_T")


def _typed(fields: Mapping[str, object], key: str, kind: type[_T], nullable: bool = False) -> _T:
    if key not in fields:
        raise ValueError(f"missing field {key!r}")
    value = fields[key]
    if value is None and nullable:
        return cast("_T", None)
    if isinstance(value, bool) is not (kind is bool) or not isinstance(value, kind):
        raise ValueError(f"field {key!r} has the wrong type")
    return value


def _in(fields: Mapping[str, object], key: str, allowed: frozenset[str], nullable: bool) -> None:
    value = _typed(fields, key, str, nullable)
    if value is not None and value not in allowed:
        raise ValueError(f"field {key!r} has an unknown value {value!r}")


def expectation(fields: Mapping[str, object], prefix: str = "") -> Expectation:
    _in(fields, prefix + "behaviour", BEHAVIOURS, False)
    _in(fields, prefix + "intent", INTENTS, True)
    _in(fields, prefix + "ask_for", ASK_FORS, True)
    return Expectation(
        behaviour=cast("Behaviour", fields[prefix + "behaviour"]),
        intent=cast("Intent | None", fields[prefix + "intent"]),
        amount=_typed(fields, prefix + "amount", int, True),
        customer=_typed(fields, prefix + "customer", str, True),
        ask_for=cast("AskFor | None", fields[prefix + "ask_for"]),
        new_customer_name=_typed(fields, prefix + "new_customer_name", str, True),
    )


def _calls(spans: list[Mapping[str, object]]) -> tuple[LlmCall, ...]:
    calls = []
    for span in spans:
        if span.get("name") != "llm.intent":
            continue
        f = cast("Mapping[str, object]", span.get("fields") or {})
        model_ms = f.get("model_ms")
        calls.append(
            LlmCall(
                attempt=str(f.get("attempt", "")),
                outcome=str(f.get("outcome", "")),
                cached=cast("bool | None", f.get("cached")),
                model_ms=float(model_ms) if isinstance(model_ms, int | float) else 0.0,
                prompt_tokens=cast("int | None", f.get("prompt_tokens")),
                output_tokens=cast("int | None", f.get("output_tokens")),
            )
        )
    return tuple(calls)


def _latency(calls: tuple[LlmCall, ...]) -> float:
    """Recorded model time only: replay code time changes every run, so a report built
    from it would never repeat byte for byte. Code overhead is milliseconds and is not
    measured here."""
    return round(sum(c.model_ms for c in calls), 1)


def _probe(f: Mapping[str, object], calls: tuple[LlmCall, ...]) -> ProbeRow:
    _in(f, "llm_outcome", _OUTCOMES, False)
    for policy in POLICIES:
        _in(f, f"dir.{policy}", _DIRECTIONS, True)
    return ProbeRow(
        case_id=_typed(f, "case_id", str),
        split=_typed(f, "split", str),
        turn=_typed(f, "turn", int),
        outcome=_typed(f, "llm_outcome", str),
        runs={run: expectation(f, f"{run}.") for run in RUNS},
        directions={p: cast("str | None", f[f"dir.{p}"]) for p in POLICIES},
        llm=calls,
    )


def _turn(kind: str, f: Mapping[str, object], spans: list[Mapping[str, object]]) -> TurnRow:
    calls = _calls(spans)
    answered = kind == "eval_answer"
    return TurnRow(
        kind=kind,
        case_id=_typed(f, "case_id", str),
        split=_typed(f, "split", str),
        turn=_typed(f, "turn", int),
        answer=_typed(f, "answer", str) if answered else None,
        answer_no=_typed(f, "answer_no", int) if answered else 0,
        reply=expectation(f),
        awaiting=_typed(f, "awaiting", str, True),
        was_awaiting=_typed(f, "was_awaiting", str, True),
        said_yes=_typed(f, "said_yes", bool),
        lines_written=_typed(f, "lines_written", int),
        model_failure=_typed(f, "model_failure", str, True),
        budget_exceeded=_typed(f, "budget_exceeded", str, True),
        latency_ms=_latency(calls),
        llm=calls,
        tier=_typed(f, "tier", str, True),
    )


def _read_line(raw: str) -> ProbeRow | TurnRow | None:
    record = json.loads(raw)
    kind = record["kind"]
    if kind == "llm.warm_up":
        return None  # the warm-up is not a case; it may share the tracer file
    fields = record["fields"]
    spans = record.get("spans", [])
    if kind == "eval_probe":
        return _probe(fields, _calls(spans))
    if kind in _TURN_KINDS:
        return _turn(kind, fields, spans)
    raise ValueError(f"unknown kind {kind!r}")


def load_traces(path: Path) -> tuple[list[ProbeRow], list[TurnRow]]:
    probes: list[ProbeRow] = []
    turns: list[TurnRow] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            row = _read_line(raw)
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"line {number}: {error}") from error
        if isinstance(row, ProbeRow):
            probes.append(row)
        elif row is not None:
            turns.append(row)
    return probes, turns

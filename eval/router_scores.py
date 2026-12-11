"""Per-turn router predictions for three configurations, and the join with the case labels.
Stdlib only; a rules answer is never read for a number, only for an intent name."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, cast

from eval.metrics import Pair
from eval.router_rows import RouterRow
from eval.schema import Case, Expectation, Intent

CONFIGS: Final = ("always_llm", "rules_only", "cascade")
FAMILIES: Final[Mapping[str, str]] = {
    "add_credit": "entry", "add_payment": "entry",
    "balance": "read", "list_dues": "read", "daily_summary": "read", "reminder_draft": "read",
    "undo_last": "reversal", "correct_last": "reversal",
    "add_customer": "add_customer", "other": "other", "unclear": "none",
}  # fmt: skip


def gold_family(gold: Expectation) -> str:
    if gold.intent is not None:
        return FAMILIES[gold.intent]
    # the router cannot know a direction is unclear; the guard asks, so it is an entry turn
    return "entry" if gold.ask_for == "direction" else "none"


def _check(config: str) -> None:
    if config not in CONFIGS:
        raise ValueError(f"unknown config: {config}")


def _answered(row: RouterRow) -> bool:
    return row.rules_outcome == "answered"


def prediction(row: RouterRow, config: str) -> str | None:
    _check(config)
    if config == "always_llm":
        return row.llm_intent
    if _answered(row):
        return row.rules_intent
    return row.llm_intent if config == "cascade" else None


def intent_right(pred: str | None, gold: Expectation) -> bool:
    return gold.intent is not None and pred == gold.intent


def family_right(pred: str | None, gold: Expectation) -> bool:
    return pred is not None and FAMILIES[pred] == gold_family(gold)


def reaches_llm(row: RouterRow, config: str) -> bool:
    _check(config)
    return config == "always_llm" or (config == "cascade" and not _answered(row))


def turn_ms(row: RouterRow, config: str) -> float:
    return row.llm_ms if reaches_llm(row, config) else 0.0


def turn_tokens(row: RouterRow, config: str) -> int:
    return row.llm_tokens if reaches_llm(row, config) else 0


@dataclass(frozen=True, slots=True)
class Scored:
    row: RouterRow
    gold: Expectation
    language: str
    tags: frozenset[str]


def gold_turns(rows: Sequence[Scored]) -> list[Scored]:
    return [s for s in rows if s.gold.intent is not None]


def predicted_expectation(pred: str | None) -> Expectation:
    if pred is None or pred == "unclear":
        return Expectation("ask", None, None, None, None, None)
    if pred == "other":
        return Expectation("decline", "other", None, None, None, None)
    return Expectation("do", cast("Intent", pred), None, None, None, None)


def pairs(rows: Sequence[Scored], config: str) -> list[Pair]:
    return [(predicted_expectation(prediction(s.row, config)), s.gold) for s in gold_turns(rows)]


def join_router(cases: Mapping[str, Sequence[Case]], rows: Sequence[RouterRow]) -> list[Scored]:
    index = {(r.split, r.case_id): r for r in rows}
    joined: list[Scored] = []
    for split, split_cases in cases.items():
        for case in split_cases:
            gold = case.turns[0].expect if len(case.turns) == 1 else None
            if gold is None:
                continue
            row = index.get((split, case.id))
            if row is None:
                raise ValueError(f"run incomplete: {case.id}")
            joined.append(Scored(row, gold, case.language, case.tags))
    return joined

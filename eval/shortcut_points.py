"""Experiment B points: facts, the shortcut rule's mirror, threshold choice and the cross-fit.
Stdlib only; a fact is a label, two floats and a lexicon reading, never a sentence."""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from eval.router_scores import FAMILIES, gold_family
from eval.schema import Expectation, Intent

GRID_TOP1: Final = tuple(round(0.50 + 0.02 * i, 2) for i in range(25))
GRID_MARGIN: Final = tuple(round(0.01 * i, 2) for i in range(11))
BAR: Final = 95  # percent: family and exact-intent accuracy among answered
MIN_COVERAGE: Final = 40  # percent
_ENTRY: Final = {"credit": "add_credit", "payment": "add_payment"}


@dataclass(frozen=True, slots=True)
class Fact:
    case_id: str
    group_id: str
    gold_intent: str | None
    gold_ask_for: str | None
    label: str
    top1: float
    margin: float
    lexicon: str | None


def _fact(data: object) -> Fact:
    if not isinstance(data, dict):
        raise ValueError("not an object")
    try:
        return Fact(
            str(data["case_id"]), str(data["group_id"]), data["gold_intent"],
            data["gold_ask_for"], str(data["label"]), float(data["top1"]),
            float(data["margin"]), data["lexicon"],
        )  # fmt: skip
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"bad or missing field {exc}") from exc


def load_facts(path: Path) -> list[Fact]:
    facts: list[Fact] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            facts.append(_fact(json.loads(line)))
        except ValueError as exc:
            raise ValueError(f"facts line {number}: {exc}") from exc
    return facts


def answer(f: Fact, min_top1: float, min_margin: float) -> str | None:
    """Mirrors application.intent.shortcut.shortcut_intent; parity is tested."""
    if f.top1 < min_top1 or f.margin < min_margin:
        return None
    if f.label == "entry":
        return _ENTRY.get(f.lexicon or "")
    return f.label if f.label in FAMILIES and f.label != "add_customer" else None


@dataclass(frozen=True, slots=True)
class Point:
    min_top1: float
    min_margin: float
    n: int
    answered: int
    family_right: int
    intent_right: int


def _gold_family(f: Fact) -> str:
    gold = Expectation(
        "do", cast("Intent | None", f.gold_intent), None, None, cast("None", f.gold_ask_for), None
    )
    return gold_family(gold)


def score(facts: Sequence[Fact], min_top1: float, min_margin: float) -> Point:
    said = [(f, answer(f, min_top1, min_margin)) for f in facts]
    given = [(f, a) for f, a in said if a is not None]
    family = sum(FAMILIES[a] == _gold_family(f) for f, a in given)
    exact = sum(a == f.gold_intent for f, a in given)
    return Point(min_top1, min_margin, len(facts), len(given), family, exact)


def _meets_bar(p: Point) -> bool:
    return (
        p.answered > 0
        and p.family_right * 100 >= BAR * p.answered
        and p.intent_right * 100 >= BAR * p.answered
    )


def choose(facts: Sequence[Fact]) -> Point | None:
    points = (score(facts, t, m) for t in GRID_TOP1 for m in GRID_MARGIN)
    good = [p for p in points if _meets_bar(p)]
    return max(good, key=lambda p: (p.answered, p.min_top1, p.min_margin), default=None)


def halves(facts: Sequence[Fact]) -> tuple[list[Fact], list[Fact]]:
    groups = sorted({f.group_id for f in facts})
    first = set(groups[0::2])
    return [f for f in facts if f.group_id in first], [f for f in facts if f.group_id not in first]


@dataclass(frozen=True, slots=True)
class Decision:
    passed: bool
    dev: Point
    thresholds: Point | None


def crossfit(facts: Sequence[Fact]) -> list[tuple[Point | None, Point]]:
    """Per half: the thresholds chosen on it and the other half's numbers under them."""
    a, b = halves(facts)
    out: list[tuple[Point | None, Point]] = []
    for fit, test in ((a, b), (b, a)):
        chosen = choose(fit)  # no qualifying point: the other half gets no answers
        out.append((chosen, score(test, chosen.min_top1, chosen.min_margin) if chosen else
                    Point(0.0, 0.0, len(test), 0, 0, 0)))  # fmt: skip
    return out


def pooled(parts: Sequence[Point]) -> Point:
    total = [
        sum(getattr(p, k) for p in parts) for k in ("n", "answered", "family_right", "intent_right")
    ]
    return Point(0.0, 0.0, *total)  # fmt: skip


def passes(dev: Point) -> bool:
    return _meets_bar(dev) and dev.answered * 100 >= MIN_COVERAGE * dev.n


def decide(facts: Sequence[Fact]) -> Decision:
    dev = pooled([scored for _, scored in crossfit(facts)])
    return Decision(passes(dev), dev, choose(facts) if passes(dev) else None)

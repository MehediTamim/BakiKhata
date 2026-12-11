"""Per-intent precision, recall and F1 for the intent baseline.
Stdlib only; every pair is (predicted, gold)."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from eval.metrics import Pair

NONE: Final = "none"


@dataclass(frozen=True, slots=True)
class PRF:
    precision: float
    recall: float
    f1: float
    support: int


def _prf(tp: int, predicted: int, gold: int) -> PRF:
    precision = tp / predicted if predicted else 0.0
    recall = tp / gold if gold else 0.0
    total = precision + recall
    return PRF(precision, recall, 2 * precision * recall / total if total else 0.0, gold)


def _label(intent: str | None) -> str:
    return NONE if intent is None else intent


def per_intent(pairs: Sequence[Pair]) -> dict[str, PRF]:
    table = confusion(pairs)
    gold = Counter[str]()
    predicted = Counter[str]()
    for (g, p), count in table.items():
        gold[g] += count
        predicted[p] += count
    return {
        name: _prf(table.get((name, name), 0), predicted[name], gold[name])
        for name in sorted(gold.keys() | predicted.keys())
    }


def macro_f1(scores: Mapping[str, PRF]) -> float:
    present = [s.f1 for s in scores.values() if s.support > 0]
    return sum(present) / len(present) if present else 0.0


def confusion(pairs: Sequence[Pair]) -> dict[tuple[str, str], int]:
    return dict(Counter((_label(g.intent), _label(p.intent)) for p, g in pairs))


def out_of_scope(pairs: Sequence[Pair]) -> PRF:
    tp = sum(p.behaviour == "decline" and g.behaviour == "decline" for p, g in pairs)
    predicted = sum(p.behaviour == "decline" for p, _ in pairs)
    gold = sum(g.behaviour == "decline" for _, g in pairs)
    return _prf(tp, predicted, gold)

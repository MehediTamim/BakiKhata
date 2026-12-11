"""Experiment B gate: choose shortcut thresholds on one half of the writer groups, score the other.
Stdlib only; reads facts (labels, floats, a lexicon reading), never a sentence."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from eval.metrics import Rate
from eval.shortcut_points import (
    BAR,
    GRID_MARGIN,
    GRID_TOP1,
    MIN_COVERAGE,
    Decision,
    Fact,
    Point,
    answer,
    choose,
    crossfit,
    decide,
    halves,
    load_facts,
    score,
)  # fmt: skip

__all__ = ["GRID_MARGIN", "GRID_TOP1", "Decision", "Fact", "Point", "answer", "choose", "decide",
           "halves", "load_facts", "main", "render", "score"]  # fmt: skip


def _ratio(k: int, n: int) -> float:
    return round(k / n, 6) if n else 0.0


def decision_json(decision: Decision) -> str:
    dev, chosen = decision.dev, decision.thresholds
    body = {
        "passed": decision.passed,
        "min_top1": chosen.min_top1 if chosen else None,
        "min_margin": chosen.min_margin if chosen else None,
        "dev_coverage": _ratio(dev.answered, dev.n),
        "dev_family_accuracy": _ratio(dev.family_right, dev.answered),
        "dev_intent_accuracy": _ratio(dev.intent_right, dev.answered),
    }
    return json.dumps(body, sort_keys=True) + "\n"


def _bank_size(facts_path: Path) -> str:
    try:
        run = json.loads((facts_path.parent / "run.json").read_text(encoding="utf-8"))
        return str(run["bank_size"])
    except (OSError, ValueError, KeyError):
        return "unknown"


def _fold(chosen: Point | None, scored: Point) -> str:
    cut = f"top1 {chosen.min_top1}, margin {chosen.min_margin}" if chosen else "no point qualifies"
    other = f"{Rate(scored.answered, scored.n).cell()} answered"
    return f"{cut}; other half: {other}, family {Rate(scored.family_right, scored.answered).cell()}"


def _curve(facts: Sequence[Fact]) -> list[str]:
    best = choose(facts)
    margin = best.min_margin if best else 0.0
    rows = []
    for top1 in GRID_TOP1:
        p = score(facts, top1, margin)
        rows.append(
            f"| {top1} | {_ratio(p.answered, p.n):.2f} | {_ratio(p.family_right, p.answered):.2f} |"
        )
    return ["| min_top1 | coverage | family accuracy |", "|---|---|---|", *rows]


def render(facts: Sequence[Fact], decision: Decision, bank_size: str = "unknown") -> str:
    dev = decision.dev
    verdict = "PASSED" if decision.passed else "FAILED (a negative result is reported)"
    lines = [
        "# Experiment B: embedding shortcut", "",
        "## Run facts", "",
        f"- n: {len(facts)}; groups: {len({f.group_id for f in facts})}; bank size: {bank_size}",
        "- held-out used: no", "",
        "## Gate", "",
        f"- dev coverage: {Rate(dev.answered, dev.n).cell()}",
        f"- dev family accuracy: {Rate(dev.family_right, dev.answered).cell()}",
        f"- dev intent accuracy among answered: {Rate(dev.intent_right, dev.answered).cell()}",
        f"- bars: family and intent >= {BAR}% among answered, coverage >= {MIN_COVERAGE}%",
        f"- verdict: {verdict}", "",
        "## Cross-fit", "",
        *[f"- half {i}: {_fold(c, s)}" for i, (c, s) in enumerate(crossfit(facts), start=1)], "",
        "## Threshold curve (train only)", "",
        *_curve(facts),
    ]  # fmt: skip
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("facts", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--decision", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        facts = load_facts(args.facts)
    except (ValueError, OSError) as err:
        print(err if isinstance(err, ValueError) else f"cannot read facts: {type(err).__name__}")
        return 2
    decision = decide(facts)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render(facts, decision, _bank_size(args.facts)), encoding="utf-8")
    args.decision.write_text(decision_json(decision), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

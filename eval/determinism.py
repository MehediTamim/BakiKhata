"""Compare two fresh record runs of the same cases. Stdlib only; the
output lists case ids and field names, never a sentence. A cache that already held replies
makes the check meaningless, so it is refused."""

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from eval.schema import Expectation
from eval.trace_rows import LlmCall, TurnRow, load_traces

FIELDS: Final = ("model", "behaviour", "intent", "amount", "direction", "customer", "final")
Fields = Mapping[str, Mapping[str, str]]


class SameCache(Exception):  # noqa: N818 - the name is the plan's term
    """The two runs are not independent: one cache, or replies served from a cache."""


@dataclass(frozen=True, slots=True)
class Difference:
    case_id: str
    field: str
    first: str
    second: str


def compare(first: Fields, second: Fields) -> list[Difference]:
    found: list[Difference] = []
    for case_id in sorted(first.keys() | second.keys()):
        a, b = first.get(case_id), second.get(case_id)
        if a is None or b is None:
            found.append(Difference(case_id, "case", "present" if a else "missing",
                                    "present" if b else "missing"))  # fmt: skip
            continue
        found += [Difference(case_id, f, a[f], b[f]) for f in FIELDS if a[f] != b[f]]
    return found


def check_sources(cache_a: Path, cache_b: Path) -> None:
    if cache_a.resolve() == cache_b.resolve():
        raise SameCache("both runs used the same cache file")


def _label(e: Expectation) -> str:
    return "|".join(str(x) for x in (e.behaviour, e.intent, e.amount, e.customer, e.ask_for))


def _model_hash(calls: Sequence[LlmCall]) -> str:
    seen = [(c.attempt, c.outcome, c.prompt_tokens, c.output_tokens) for c in calls]
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()[:16]


def _row(turns: Sequence[TurnRow], calls: Sequence[LlmCall]) -> dict[str, str]:
    first, last = turns[0].reply, turns[-1].reply
    return {
        "model": _model_hash(calls),
        "behaviour": first.behaviour,
        "intent": str(first.intent),
        "amount": str(first.amount),
        "direction": str(first.direction),
        "customer": str(first.customer),
        "final": _label(last),
    }


def run_fields(run_dir: Path) -> dict[str, dict[str, str]]:
    probes, turns = load_traces(run_dir / "traces.jsonl")
    calls: dict[str, list[LlmCall]] = defaultdict(list)
    groups: dict[str, list[TurnRow]] = defaultdict(list)
    for p in probes:
        calls[f"{p.case_id}.{p.turn}"] += p.llm
    for t in turns:
        groups[f"{t.case_id}.{t.turn}"].append(t)
        calls[f"{t.case_id}.{t.turn}"] += t.llm
    if any(c.cached for group in calls.values() for c in group):
        raise SameCache(f"{run_dir.name} served replies from a cache; it is not a fresh record")
    return {key: _row(rows, calls[key]) for key, rows in groups.items()}


def summary(first: Fields, second: Fields, scope: str) -> dict[str, object]:
    diffs = compare(first, second)
    cases = len(first.keys() | second.keys())
    return {
        "cases": cases,
        "identical": cases - len({d.case_id for d in diffs}),
        "differences": [
            {"case_id": d.case_id, "field": d.field, "first": d.first, "second": d.second}
            for d in diffs
        ],
        "scope": scope,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_a", type=Path)
    parser.add_argument("run_b", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scope", choices=("full", "slice-60"), default="full")
    parser.add_argument("--cache-a", type=Path)
    parser.add_argument("--cache-b", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cache_a and args.cache_b:
            check_sources(args.cache_a, args.cache_b)
        result = summary(run_fields(args.run_a), run_fields(args.run_b), args.scope)
    except (SameCache, ValueError, OSError) as error:
        print(f"determinism refused: {error}")
        return 1
    args.out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"{result['identical']} of {result['cases']} cases identical")
    return 0


if __name__ == "__main__":
    sys.exit(main())

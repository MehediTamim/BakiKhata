"""Score a recorded ablation run: refuse unverified gated splits, join the trace
rows to the labels, write the report. No model runs here; the report holds numbers only."""

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path

from eval.ablation_detail import confusion_table, final_table, intent_tables, operations
from eval.ablation_tables import (
    Scored,
    ablation_table,
    direction_table,
    llm_table,
    mcnemar_table,
)
from eval.check_verified import CASES_DIR, GATED, problem
from eval.load import load_cases
from eval.metrics import CaseFinal
from eval.schema import Case
from eval.shopkeeper import final_case
from eval.trace_rows import ProbeRow, TurnRow, load_traces

NOT_MEASURED = (
    "- code overhead and CPU seconds: live traces",
    "- the cascade and per-tier coverage: the router run",
    "- voice: the speech run",
    "- a second live run",
)


def join(
    cases: Mapping[str, Sequence[Case]], probes: Sequence[ProbeRow], turns: Sequence[TurnRow]
) -> list[Scored]:
    probe_at = {(p.case_id, p.turn): p for p in probes}
    turn_at = {(t.case_id, t.turn): t for t in turns if t.kind == "eval_turn"}
    rows = []
    for split, split_cases in cases.items():
        for case in split_cases:
            for index, turn in enumerate(case.turns):
                if turn.expect is None:
                    continue
                probe, system = probe_at.get((case.id, index)), turn_at.get((case.id, index))
                if probe is None or system is None:
                    raise ValueError(f"run incomplete: {case.id} turn {index}")
                runs = {**probe.runs, "r5": system.reply}
                rows.append(
                    Scored(
                        case.id,
                        split,
                        case.language,
                        turn.expect,
                        runs,
                        probe.directions,
                        probe,
                        system,
                    )
                )
    return rows


def finals(
    cases: Mapping[str, Sequence[Case]], turns: Sequence[TurnRow]
) -> dict[str, list[CaseFinal]]:
    by_case: dict[str, list[TurnRow]] = defaultdict(list)
    for t in turns:
        by_case[t.case_id].append(t)
    finals: dict[str, list[CaseFinal]] = {}
    for split, split_cases in cases.items():
        single = [c for c in split_cases if len(c.turns) == 1 and c.turns[0].expect]
        done = [final_case(c.turns[0].expect, by_case[c.id]) for c in single if c.turns[0].expect]
        if done:
            finals[split] = done
    return finals


def _facts(run: Mapping[str, object]) -> list[str]:
    splits = [str(s) for s in run["splits"]]  # type: ignore[attr-defined]
    gated = all(s in GATED for s in splits)
    verified = "yes" if gated else "gated splits yes; dev splits are not gated"
    return [
        "## Run facts",
        "",
        f"- model: {run['model']}",
        f"- digest: {run['digest']}",
        f"- prompt SHA-256: {run['prompt_sha256']}",
        f"- options: {json.dumps(run['options'], sort_keys=True)}",
        f"- splits: {', '.join(splits)}",
        f"- limit: {run['limit']}",
        f"- cases: {json.dumps(run['cases'], sort_keys=True)}",
        f"- labels verified: {verified}",
    ]


def _section(title: str, lines: Sequence[str]) -> list[str]:
    return ["", f"## {title}", "", *lines]


def render(
    run: Mapping[str, object],
    rows: Sequence[Scored],
    turns: Sequence[TurnRow],
    finals: Mapping[str, Sequence[CaseFinal]],
) -> str:
    out = ["# Ablation: runs 1 to 5 and the direction policy (run 10)", "", *_facts(run)]
    for split in [str(s) for s in run["splits"]]:  # type: ignore[attr-defined]
        part = [r for r in rows if r.split == split]
        out += _section(f"Ablation: {split}", ablation_table(part))
    out += _section("Ablation: all scored splits", ablation_table(rows))
    out += _section("Paired comparisons (exact McNemar)", mcnemar_table(rows))
    out += _section("LLM alone: validity and accuracy", llm_table(rows))
    out += _section("Direction policy (run 10)", direction_table(rows))
    out += _section("Intents (run 1 and run 5)", intent_tables(rows))
    out += _section("Confusion matrix (run 5)", confusion_table(rows))
    out += _section("Draft and final accuracy (run 5)", final_table(finals))
    out += ["", *operations(rows, turns)]
    out += _section("Not measured", NOT_MEASURED)
    return "\n".join(out) + "\n"


def _refusal(splits: Sequence[str], cases_dir: Path) -> str | None:
    for split in splits:
        if split not in GATED:
            continue
        found = problem(split, cases_dir)
        if isinstance(found, str) or found:
            return found if isinstance(found, str) else f"unverified: {split}.jsonl {found}"
    return None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--cases", type=Path, default=CASES_DIR)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    run = json.loads((args.run / "run.json").read_text(encoding="utf-8"))
    refused = _refusal(run["splits"], args.cases)
    if refused:
        print(refused)
        return 1
    limit = run["limit"]  # a dev run records only the first `limit` cases of each split
    cases = {s: load_cases(args.cases / f"{s}.jsonl")[:limit] for s in run["splits"]}
    try:
        probes, turns = load_traces(args.run / "traces.jsonl")
        rows = join(cases, probes, turns)
    except ValueError as error:
        print(error)
        return 2
    report = render(run, rows, turns, finals(cases, turns))
    (args.report or args.run / "report.md").write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

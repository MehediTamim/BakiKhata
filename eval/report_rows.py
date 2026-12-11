"""Run folders read into the rows the final report scores. Stdlib only; a row holds
ids, tags and labels, never a sentence."""

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from eval.load import load_cases
from eval.metrics import CaseFinal
from eval.router_system import silent_writes, system_turns
from eval.run_ablation import finals
from eval.schema import Case, Expectation
from eval.trace_rows import TurnRow, load_traces


@dataclass(frozen=True, slots=True)
class CaseRow:
    """One labelled turn of the full system: the gold label, the system reply, safety flags."""

    case_id: str
    split: str
    tags: frozenset[str]
    source: str
    gold: Expectation
    pred: Expectation
    silent_write: bool


def run_cases(run_dir: Path, cases_dir: Path) -> tuple[dict[str, object], dict[str, list[Case]]]:
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    return run, {s: load_cases(cases_dir / f"{s}.jsonl") for s in run["splits"]}


def case_rows(cases: Mapping[str, Sequence[Case]], turns: Sequence[TurnRow]) -> list[CaseRow]:
    by_key: dict[tuple[str, str, int], list[TurnRow]] = defaultdict(list)
    for t in turns:
        by_key[(t.split, t.case_id, t.turn)].append(t)
    meta = {(s, c.id): c for s, group in cases.items() for c in group}
    rows = []
    for st in system_turns(cases, turns):
        case = meta[(st.split, st.case_id)]
        silent = silent_writes(by_key[st.key]) > 0
        rows.append(
            CaseRow(st.case_id, st.split, case.tags, case.source, st.gold, st.turn.reply, silent)
        )
    return rows


@dataclass(frozen=True, slots=True)
class RunView:
    rows: list[CaseRow]
    turns: list[TurnRow]
    finals: dict[str, list[CaseFinal]]


def load_run(run_dir: Path, cases_dir: Path) -> RunView | None:
    """None when the run folder does not exist; a broken run raises ValueError."""
    if not (run_dir / "run.json").exists():
        return None
    _, cases = run_cases(run_dir, cases_dir)
    turns = load_traces(run_dir / "traces.jsonl")[1]
    return RunView(case_rows(cases, turns), turns, finals(cases, turns))

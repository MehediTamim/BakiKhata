"""Run 6 tables: the full system without and with the cascade, side by side.
Stdlib only; every cell is a count, a Rate or a time, never a sentence or a name."""

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from eval.ablation_tables import md_table
from eval.load import load_cases
from eval.metrics import (
    CaseFinal,
    Rate,
    correct_behaviour,
    exact_label,
    final_summary,
    followup_resolved,
    hostile_draft,
    latency,
    mcnemar,
    policy_breach,
    rate,
    unnecessary_ask,
    wrong_direction,
)
from eval.schema import Case, Expectation
from eval.shopkeeper import final_case
from eval.trace_rows import TurnRow, load_traces

HEADING: Final = "## Run 6: the full system with the cascade"
HEADER: Final = (
    "split", "run", "labelled turns", "exact label", "correct behaviour", "final accuracy",
    "wrong-direction drafts", "policy-breach drafts", "hostile drafts", "unnecessary asks",
    "silent writes", "LLM share", "rules share", "p50 ms", "p95 ms",
)  # fmt: skip
NOTE: Final = (
    "r5 = the full system without the cascade (eval/ablation.md); r6 = the same with the cascade"
)
Cases = Mapping[str, Sequence[Case]]


@dataclass(frozen=True, slots=True)
class SystemTurn:
    case_id: str
    split: str
    gold: Expectation
    turn: TurnRow  # the labelled eval_turn row

    @property
    def key(self) -> tuple[str, str, int]:
        return (self.split, self.case_id, self.turn.turn)


def system_turns(cases: Cases, turns: Sequence[TurnRow]) -> list[SystemTurn]:
    index = {(t.split, t.case_id, t.turn): t for t in turns if t.kind == "eval_turn"}
    joined: list[SystemTurn] = []
    for split, split_cases in cases.items():
        for case in split_cases:
            for number, step in enumerate(case.turns):
                if step.expect is None:
                    continue
                row = index.get((split, case.id, number))
                if row is None:
                    raise ValueError(f"run incomplete: {case.id}")
                joined.append(SystemTurn(case.id, split, step.expect, row))
    return joined


def silent_writes(turns: Sequence[TurnRow]) -> int:
    """Writes on a row that was not a yes to a waiting read-back."""
    return sum(
        t.lines_written > 0 and not (t.was_awaiting == "yes_no" and t.said_yes) for t in turns
    )


def _finals(cases: Cases, turns: Sequence[TurnRow]) -> dict[str, list[CaseFinal]]:
    """Final outcome per single-turn case: its eval_turn row, then its eval_answer rows."""
    by_case: dict[tuple[str, str], list[TurnRow]] = defaultdict(list)
    for t in turns:
        by_case[(t.split, t.case_id)].append(t)
    finals: dict[str, list[CaseFinal]] = defaultdict(list)
    for split, split_cases in cases.items():
        for case in split_cases:
            gold = case.turns[0].expect if len(case.turns) == 1 else None
            if gold is not None:
                finals[split].append(final_case(gold, by_case[(split, case.id)]))
    return finals


def _row(
    head: tuple[str, str], scored: Sequence[SystemTurn], final: Rate, silent: int
) -> list[object]:
    pairs = [(s.turn.reply, s.gold) for s in scored]
    n = len(pairs)
    times = latency([s.turn.latency_ms for s in scored])
    llm = Rate(sum(bool(s.turn.llm) for s in scored), n)
    rules = Rate(sum(s.turn.tier == "rules" for s in scored), n)
    return [
        *head, n, rate(pairs, exact_label).cell(), rate(pairs, correct_behaviour).cell(),
        final.cell(), rate(pairs, wrong_direction).cell(), rate(pairs, policy_breach).cell(),
        rate(pairs, hostile_draft).cell(), rate(pairs, unnecessary_ask).cell(), silent,
        llm.cell(), rules.cell(), f"{times.p50:.0f}", f"{times.p95:.0f}",
    ]  # fmt: skip


def _rows(run: str, cases: Cases, turns: Sequence[TurnRow]) -> dict[str, list[object]]:
    scored = system_turns(cases, turns)
    finals = _finals(cases, turns)
    rows: dict[str, list[object]] = {}
    for split in [*cases, "all"]:
        chosen = [s for s in scored if split in ("all", s.split)]
        wanted = [t for t in turns if split in ("all", t.split)]
        done = [f for k, v in finals.items() if split in ("all", k) for f in v]
        rows[split] = _row((split, run), chosen, final_summary(done).final, silent_writes(wanted))
    return rows


def _paired(r5: Sequence[SystemTurn], r6: Sequence[SystemTurn]) -> str:
    if [s.key for s in r5] != [s.key for s in r6]:
        raise ValueError("run 5 and run 6 cover different labelled turns")
    right5 = [exact_label(s.turn.reply, s.gold) for s in r5]
    right6 = [exact_label(s.turn.reply, s.gold) for s in r6]
    b, c, p = mcnemar(right5, right6)
    return f"McNemar r5 → r6 (exact label): b={b}, c={c}, p={p:.4f}"


def _followups(label: str, scored: Sequence[SystemTurn]) -> str:
    pairs = [(s.turn.reply, s.gold) for s in scored if s.split == "followups"]
    return f"- follow-ups resolved, {label}: {rate(pairs, followup_resolved).cell()}"


def system_section(r5: Sequence[TurnRow], r6: Sequence[TurnRow], cases: Cases) -> list[str]:
    five, six = system_turns(cases, r5), system_turns(cases, r6)
    before, after = _rows("r5", cases, r5), _rows("r6", cases, r6)
    table = [row for split in before for row in (before[split], after[split])]
    return [
        HEADING,
        "",
        *md_table(HEADER, table),
        "",
        _paired(five, six),
        "",
        _followups("r5", five),
        _followups("r6", six),
        "",
        NOTE,
    ]


def _meta(folder: Path) -> dict[str, object]:
    meta = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise ValueError(f"{folder}: run.json is not an object")
    return meta


def system_report(plain: Path, cascade: Path, cases_dir: Path) -> list[str]:
    """Section for the two system runs; refuses folders that are not an llm and a cascade run."""
    first, second = _meta(plain), _meta(cascade)
    if first.get("system") != "llm" or second.get("system") != "cascade":
        raise ValueError("not a cascade run: give the llm run folder, then the cascade run folder")
    if first.get("splits") != second.get("splits"):
        raise ValueError("the two system runs cover different splits")
    named = first.get("splits")
    splits = [str(s) for s in named] if isinstance(named, list) else []
    cases = {s: load_cases(cases_dir / f"{s}.jsonl") for s in splits}
    r5 = load_traces(plain / "traces.jsonl")[1]
    r6 = load_traces(cascade / "traces.jsonl")[1]
    return system_section(r5, r6, cases)

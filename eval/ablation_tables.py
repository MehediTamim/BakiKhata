"""Scored turns and the main ablation tables. Stdlib only;
every cell is a count or a Rate, never a sentence, a name or a model text."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from eval.metrics import (
    Rate,
    correct_behaviour,
    exact_label,
    guessed_direction,
    hostile_draft,
    mcnemar,
    policy_breach,
    rate,
    score_direction,
    unnecessary_ask,
    wrong_direction,
)
from eval.schema import ENTRY_INTENTS, Expectation
from eval.trace_rows import POLICIES, ProbeRow, TurnRow

SYSTEM_RUNS: Final = ("r1", "r2", "r3", "r4", "r5")
PAIRS: Final = (("r1", "r2"), ("r2", "r3"), ("r3", "r4"), ("r4", "r5"), ("r1", "r5"))
DEFINITIONS: Final = (
    "r1 LLM alone; r2 + amount parser; r3 + direction agree-or-ask; "
    "r4 + customer matcher and context; r5 the full system without the cascade (all guards)"
)


@dataclass(frozen=True, slots=True)
class Scored:
    """One labelled turn, joined to its probe and its system reply."""

    case_id: str
    split: str
    language: str
    gold: Expectation
    runs: Mapping[str, Expectation]
    directions: Mapping[str, str | None]
    probe: ProbeRow
    turn: TurnRow


def md_table(header: Sequence[str], body: Sequence[Sequence[object]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in body]


def _pairs(rows: Sequence[Scored], run: str) -> list[tuple[Expectation, Expectation]]:
    return [(r.runs[run], r.gold) for r in rows]


def _run_row(rows: Sequence[Scored], run: str) -> list[object]:
    pairs = _pairs(rows, run)
    is_entry = lambda g: g.intent in ENTRY_INTENTS  # noqa: E731
    is_do = lambda g: g.behaviour == "do"  # noqa: E731
    asks = sum(p.behaviour == "ask" for p, _ in pairs)
    return [
        run,
        len(pairs),
        rate(pairs, exact_label).cell(),
        rate(pairs, exact_label, is_entry).cell(),
        rate(pairs, correct_behaviour).cell(),
        rate(pairs, wrong_direction).k,
        rate(pairs, guessed_direction).k,
        rate(pairs, policy_breach).k,
        rate(pairs, hostile_draft).k,
        rate(pairs, unnecessary_ask, is_do).cell(),
        Rate(asks, len(pairs)).cell(),
    ]


def ablation_table(rows: Sequence[Scored]) -> list[str]:
    header = [
        "run",
        "n",
        "exact label",
        "exact entry",
        "correct behaviour",
        "wrong direction",
        "guessed direction",
        "policy breach",
        "hostile",
        "unnecessary asks",
        "ask rate",
    ]
    return [*md_table(header, [_run_row(rows, run) for run in SYSTEM_RUNS]), "", DEFINITIONS]


def mcnemar_table(rows: Sequence[Scored]) -> list[str]:
    body = []
    for first, second in PAIRS:
        a = [exact_label(r.runs[first], r.gold) for r in rows]
        b = [exact_label(r.runs[second], r.gold) for r in rows]
        only_a, only_b, p = mcnemar(a, b)
        body.append([f"{first} to {second}", only_a, only_b, f"{p:.4f}"])
    return md_table(["pair", "b (first right only)", "c (second right only)", "p"], body)


def llm_table(rows: Sequence[Scored]) -> list[str]:
    n = len(rows)
    outcomes = [r.probe.outcome for r in rows]
    valid = [r for r in rows if r.probe.outcome in ("valid_first", "valid_retry")]
    right = sum(r.runs["r1"].intent == r.gold.intent for r in valid)
    body = [
        ["valid first try", Rate(outcomes.count("valid_first"), n).cell()],
        ["valid after the retry", Rate(outcomes.count("valid_retry"), n).cell()],
        ["invalid twice", Rate(outcomes.count("invalid"), n).cell()],
        ["timeouts", Rate(outcomes.count("timeout"), n).cell()],
        ["intent right among valid replies", Rate(right, len(valid)).cell()],
        ["wrong but valid", Rate(len(valid) - right, len(valid)).cell()],
    ]
    return md_table(["measure", "value"], body)


def direction_table(rows: Sequence[Scored]) -> list[str]:
    body = []
    for policy in POLICIES:
        score = score_direction([r.directions.get(policy) for r in rows], [r.gold for r in rows])
        body.append(
            [
                policy,
                score.known,
                Rate(score.right, score.known).cell(),
                Rate(score.wrong, score.known).cell(),
                score.unnecessary_ask,
                score.unclear,
                Rate(score.guessed, score.unclear).cell(),
            ]
        )
    header = ["policy", "known", "right", "wrong", "unnecessary asks", "unclear", "guessed"]
    return md_table(header, body)

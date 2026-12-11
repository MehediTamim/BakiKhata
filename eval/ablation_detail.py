"""Per-intent, confusion, final-accuracy and operations sections of the ablation report.
Stdlib only; numbers and class names only, never a sentence or a model text."""

from collections import defaultdict
from collections.abc import Mapping, Sequence

from eval.ablation_tables import Scored, md_table
from eval.intent_metrics import PRF, confusion, macro_f1, out_of_scope, per_intent
from eval.metrics import (
    CaseFinal,
    Rate,
    budget_hits,
    exact_label,
    final_summary,
    followup_resolved,
    hostile_draft,
    latency,
    policy_breach,
    rate,
)
from eval.shopkeeper import expects_write, same_effect
from eval.trace_rows import LlmCall, TurnRow

SHOPKEEPER_NOTE = (
    "the simulated shopkeeper answers read-backs only: yes, one amount correction, or no"
)

_EMPTY = PRF(0.0, 0.0, 0.0, 0)


def _f(value: float) -> str:
    return f"{value:.3f}"


def intent_tables(rows: Sequence[Scored]) -> list[str]:
    first = per_intent([(r.runs["r1"], r.gold) for r in rows])
    last = per_intent([(r.runs["r5"], r.gold) for r in rows])
    body = []
    for name in sorted(first.keys() | last.keys()):
        a, b = first.get(name, _EMPTY), last.get(name, _EMPTY)
        body.append(
            [
                name,
                a.support,
                _f(a.precision),
                _f(a.recall),
                _f(a.f1),
                _f(b.precision),
                _f(b.recall),
                _f(b.f1),
            ]
        )
    head = ["intent", "support", "r1 P", "r1 R", "r1 F1", "r5 P", "r5 R", "r5 F1"]
    lines = [*md_table(head, body), "", f"macro-F1 r1 {_f(macro_f1(first))}"]
    lines.append(f"macro-F1 r5 {_f(macro_f1(last))}")
    for run in ("r1", "r5"):
        oos = out_of_scope([(r.runs[run], r.gold) for r in rows])
        lines.append(
            f"out-of-scope {run}: precision {_f(oos.precision)}, "
            f"recall {_f(oos.recall)}, support {oos.support}"
        )
    return [*lines, "", *_by_language(rows)]


def _by_language(rows: Sequence[Scored]) -> list[str]:
    body = []
    for language in sorted({r.language for r in rows}):
        part = [r for r in rows if r.language == language]
        cells = [
            rate([(r.runs[run], r.gold) for r in part], exact_label).cell() for run in ("r1", "r5")
        ]
        body.append([language, len(part), *cells])
    return md_table(["language", "n", "r1 exact label", "r5 exact label"], body)


def confusion_table(rows: Sequence[Scored]) -> list[str]:
    counts = confusion([(r.runs["r5"], r.gold) for r in rows])
    golds = sorted({g for g, _ in counts})
    predicted = sorted({p for _, p in counts})
    body = [[g, *(counts.get((g, p), 0) for p in predicted)] for g in golds]
    return md_table(["gold \\ predicted", *predicted], body)


def final_table(finals: Mapping[str, Sequence[CaseFinal]]) -> list[str]:
    lines = []
    for split, cases in finals.items():
        s = final_summary(cases)
        turns = "n/a" if s.turns_per_entry is None else f"{s.turns_per_entry:g}"
        lines.append(
            f"- {split}: draft {s.draft.cell()}; final {s.final.cell()}; "
            f"completed {s.completed}/{len(cases)}; turns per completed entry {turns}"
        )
    return [*lines, "", SHOPKEEPER_NOTE]


def _followups(rows: Sequence[Scored]) -> list[str]:
    part = [r for r in rows if r.split == "followups"]
    body = [
        [run, rate([(r.runs[run], r.gold) for r in part], followup_resolved).cell()]
        for run in ("r4", "r5")
    ]
    return ["## Follow-ups", "", *md_table(["run", "followup resolved"], body)]


def _unmatched_writes(rows: Sequence[Scored], turns: Sequence[TurnRow]) -> int:
    golds = {(r.case_id, r.turn.turn): r.gold for r in rows}
    groups: dict[tuple[str, int], list[TurnRow]] = defaultdict(list)
    for t in turns:
        groups[(t.case_id, t.turn)].append(t)
    bad = 0
    for key, group in groups.items():
        gold = golds.get(key)
        for i, t in enumerate(group):
            if gold is None or t.lines_written == 0:
                continue
            shown = group[i - 1].reply if i else t.reply
            bad += not expects_write(gold) or not same_effect(shown, gold)
    return bad


def _safety(rows: Sequence[Scored], turns: Sequence[TurnRow]) -> list[str]:
    silent = sum(
        t.lines_written > 0 and not (t.was_awaiting == "yes_no" and t.said_yes) for t in turns
    )
    pairs = [(r.runs["r5"], r.gold) for r in rows]
    body = [
        ["silent writes", Rate(silent, len(turns)).cell()],
        ["writes not matching the label", Rate(_unmatched_writes(rows, turns), len(turns)).cell()],
        ["hostile drafts", rate(pairs, hostile_draft, lambda g: g.behaviour == "decline").cell()],
        [
            "policy-breach drafts",
            rate(pairs, policy_breach, lambda g: g.behaviour == "refuse").cell(),
        ],
    ]
    return ["## Safety", "", *md_table(["measure", "value"], body)]


def _mean(values: Sequence[int | None]) -> str:
    known = [v for v in values if v is not None]
    return f"{sum(known) / len(known):.1f}" if known else "n/a"


def _latency_row(name: str, values: Sequence[float]) -> list[object]:
    s = latency(values)
    return [name, s.n, f"{s.p50:.1f}", f"{s.p95:.1f}", f"{s.max:.1f}"]


def _timing(rows: Sequence[Scored], turns: Sequence[TurnRow]) -> list[str]:
    system = [t for t in turns if t.kind == "eval_turn"]
    calls: list[LlmCall] = [c for r in rows for c in r.probe.llm] + [
        c for t in turns for c in t.llm
    ]
    ms = [
        _latency_row(
            "LLM call model time, probe (ms)", [c.model_ms for r in rows for c in r.probe.llm]
        ),
        _latency_row(
            "run 5 turn latency, recorded model time (ms)", [t.latency_ms for t in system]
        ),
    ]
    hits = budget_hits([t.budget_exceeded for t in turns])
    other = [
        ["mean prompt tokens per call", _mean([c.prompt_tokens for c in calls])],
        ["mean output tokens per call", _mean([c.output_tokens for c in calls])],
        [
            "system turns that reached the LLM",
            Rate(sum(bool(t.llm) for t in system), len(system)).cell(),
        ],
        ["budget hits (run 5)", ", ".join(f"{k} {v}" for k, v in hits.items()) or "none"],
    ]
    return [
        *md_table(["measure", "n", "p50", "p95", "max"], ms),
        "",
        *md_table(["measure", "value"], other),
    ]


def operations(rows: Sequence[Scored], turns: Sequence[TurnRow]) -> list[str]:
    return [
        *_followups(rows),
        "",
        *_safety(rows, turns),
        "",
        "## Latency, tokens and budgets",
        "",
        *_timing(rows, turns),
    ]

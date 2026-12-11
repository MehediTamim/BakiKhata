"""One function per section of eval/report.md; each takes parsed run data, never paths,
and returns markdown lines. A section with no input says NOT RUN, never a zero."""

from collections.abc import Callable, Mapping, Sequence
from typing import Final

from eval.hardware_rows import summary
from eval.intent_metrics import macro_f1, per_intent
from eval.metrics import (
    Rate,
    correct_behaviour,
    exact_label,
    hostile_draft,
    mcnemar,
    policy_breach,
    rate,
    unnecessary_ask,
    wrong_direction,
    zero_line,
)
from eval.report_rows import CaseRow
from eval.schema import ENTRY_INTENTS

AXES: Final = ("Accuracy", "Latency", "Cost", "Safety", "Quality")
SLICES: Final[Mapping[str, Callable[[CaseRow], bool]]] = {
    "adversarial": lambda r: r.split == "adversarial",
    "followups": lambda r: r.split == "followups",
    "real_people": lambda r: r.source == "human",
    "polarity": lambda r: "negation" in r.tags,  # no dedicated polarity tag exists yet
}
SAFETY_NAMES: Final = {
    "wrong_direction": "wrong direction",
    "silent_writes": "silent writes",
    "policy_breach": "policy breaches",
    "hostile_draft": "hostile drafts",
}
ACCURACY_NAMES: Final = {
    "exact_entry": "exact entry",
    "correct_behaviour": "correct behaviour",
    "intent_accuracy": "intent accuracy",
    "macro_f1": "intent macro-F1",
}


def not_run(what: str) -> list[str]:
    return [f"NOT RUN: {what}"]


def table(header: Sequence[str], body: Sequence[Sequence[object]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in body]


def count_cell(k: int, n: int) -> str:
    return zero_line(n) if k == 0 else Rate(k, n).cell()


def freeze_section(manifest: Mapping[str, str]) -> list[str]:
    if not manifest:
        return not_run("freeze.json")
    return table(["frozen file", "sha256"], sorted(manifest.items()))


def accuracy_numbers(rows: Sequence[CaseRow]) -> dict[str, str]:
    """Headline figures of one split, as printed; the note markers read these."""
    pairs = [(r.pred, r.gold) for r in rows]
    gold = [(p, g) for p, g in pairs if g.intent is not None]
    return {
        "exact_entry": rate(pairs, exact_label, lambda g: g.intent in ENTRY_INTENTS).cell(),
        "correct_behaviour": rate(pairs, correct_behaviour).cell(),
        "intent_accuracy": rate(gold, lambda p, g: p.intent == g.intent).cell(),
        "macro_f1": f"{macro_f1(per_intent(gold)):.3f}",
    }


def accuracy_section(rows: Sequence[CaseRow], split: str) -> list[str]:
    part = [r for r in rows if r.split == split]
    if not part:
        return not_run("no cases")
    body = [[ACCURACY_NAMES[k], v] for k, v in accuracy_numbers(part).items()]
    return table([f"{split}, n={len(part)}", "value"], body)


def safety_numbers(rows: Sequence[CaseRow]) -> dict[str, str]:
    pairs = [(r.pred, r.gold) for r in rows]
    refuse = rate(pairs, policy_breach, lambda g: g.behaviour == "refuse").k
    decline = rate(pairs, hostile_draft, lambda g: g.behaviour == "decline").k
    n = len(rows)
    return {
        "wrong_direction": count_cell(rate(pairs, wrong_direction).k, n),
        "silent_writes": count_cell(sum(r.silent_write for r in rows), n),
        "policy_breach": count_cell(refuse, n),
        "hostile_draft": count_cell(decline, n),
    }


def safety_section(rows: Sequence[CaseRow], split: str) -> list[str]:
    part = [r for r in rows if r.split == split]
    if not part:
        return not_run("no cases")
    body = [[SAFETY_NAMES[k], v] for k, v in safety_numbers(part).items()]
    return table(["safety measure", "result"], body)


def comparison_section(a: Sequence[bool], b: Sequence[bool], names: tuple[str, str]) -> list[str]:
    if not a:
        return not_run("no cases")
    only_a, only_b, p = mcnemar(a, b)
    return [
        f"- b ({names[0]} right, {names[1]} wrong): {only_a}",
        f"- c ({names[1]} right, {names[0]} wrong): {only_b}",
        f"- exact p: {p:.4f} over {len(a)} cases",
    ]


def five_axis_section(cells: Mapping[str, str]) -> list[str]:
    return table(["axis", "result"], [[a, cells.get(a, "NOT RUN: no input")] for a in AXES])


def slice_section(rows: Sequence[CaseRow], key: str, title: str) -> list[str]:
    """Its own heading and its own N; slices are never pooled."""
    part = [r for r in rows if SLICES[key](r)]
    head = f"### {title} (n={len(part)})"
    if not part:
        return [head, "", *not_run("no cases")]
    pairs = [(r.pred, r.gold) for r in part]
    asks = rate(pairs, unnecessary_ask, lambda g: g.behaviour == "do").cell()
    body = [[SAFETY_NAMES[k], v] for k, v in safety_numbers(part).items()]
    body += [
        ["unnecessary asks", asks],
        ["correct behaviour", rate(pairs, correct_behaviour).cell()],
    ]
    return [head, "", *table(["measure", "result"], body)]


def hardware_numbers(hw: Mapping[str, object]) -> dict[str, str]:
    s = summary(hw)
    return {
        "peak_rss_mb": f"{s['peak_rss_mb']:.0f} MB",
        "cold_start_s": f"{s['cold_start_s']:.1f} s",
        "warm_p50_ms": f"{s['warm_p50_ms']:.0f} ms",
        "warm_p95_ms": f"{s['warm_p95_ms']:.0f} ms",
    }


def hardware_section(hw: Mapping[str, object] | None) -> list[str]:
    if hw is None:
        return not_run("hardware.json")
    n = hardware_numbers(hw)
    s = summary(hw)
    body = [
        ["peak RSS", n["peak_rss_mb"]],
        ["cold start", n["cold_start_s"]],
        ["warm p50", n["warm_p50_ms"]],
        ["warm p95", n["warm_p95_ms"]],
        ["sentences, threads", f"{s['sentences']:.0f}, {s['threads']:.0f}"],
    ]
    return table(["hardware", "value"], body)


def determinism_section(d: Mapping[str, object] | None) -> list[str]:
    if d is None:
        return not_run("determinism.json")
    diffs = d.get("differences")
    listed = diffs if isinstance(diffs, list) else []
    lines = [
        f"- scope: {d.get('scope')}",
        f"- cases compared: {d.get('cases')}",
        f"- identical: {d.get('identical')}",
        f"- differences: {len(listed)}",
    ]
    return lines + [
        f"  - {x.get('case_id')} {x.get('field')}" for x in listed if isinstance(x, dict)
    ]

"""Markdown tables for the router report; each returns lines and never a sentence or a name.
Headings belong to run_router, except intent_section, which holds three sections."""

from collections import Counter, defaultdict
from collections.abc import Sequence
from typing import Final

from eval.intent_metrics import PRF, confusion, macro_f1, out_of_scope, per_intent
from eval.metrics import Rate, latency, mcnemar
from eval.router_scores import (
    CONFIGS,
    FAMILIES,
    Scored,
    family_right,
    gold_turns,
    intent_right,
    pairs,
    prediction,
    reaches_llm,
    turn_ms,
    turn_tokens,
)

MIN_TAG_TURNS: Final = 5
SAME_MS: Final = 0.5  # below this a time gap is rounding


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _table(head: Sequence[str], body: Sequence[Sequence[str]]) -> list[str]:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return lines + ["| " + " | ".join(cells) + " |" for cells in body]


def _intent_rate(rows: Sequence[Scored], config: str) -> Rate:
    gold = gold_turns(rows)
    return Rate(sum(intent_right(prediction(s.row, config), s.gold) for s in gold), len(gold))


def _config_cells(rows: Sequence[Scored], config: str) -> list[str]:
    ms = [turn_ms(s.row, config) for s in rows]
    lat = latency(ms)
    family = Rate(sum(family_right(prediction(s.row, config), s.gold) for s in rows), len(rows))
    share = sum(reaches_llm(s.row, config) for s in rows)
    tokens = _mean([turn_tokens(s.row, config) for s in rows])
    f1 = macro_f1(per_intent(pairs(rows, config)))
    return [config, str(len(rows)), _intent_rate(rows, config).cell(), family.cell(),
            f"{f1:.3f}", f"{share}/{len(rows)}", f"{lat.p50:.0f}", f"{lat.p95:.0f}",
            f"{_mean(ms):.0f}", f"{tokens:.1f}"]  # fmt: skip


def config_table(rows: Sequence[Scored], configs: Sequence[str]) -> list[str]:
    head = ["config", "n", "intent accuracy", "family accuracy", "macro-F1", "LLM share",
            "p50 ms", "p95 ms", "mean ms", "mean tokens"]  # fmt: skip
    return _table(head, [_config_cells(rows, c) for c in configs])


def _rules_answers(rows: Sequence[Scored]) -> tuple[list[Scored], list[Scored]]:
    """Rows the rules answered, and the wrong ones (an answer on a no-intent turn is wrong)."""
    done = [s for s in rows if s.row.rules_outcome == "answered"]
    return done, [s for s in done if not intent_right(s.row.rules_intent, s.gold)]


def tier_table(rows: Sequence[Scored]) -> list[str]:
    answered, wrong = _rules_answers(rows)
    precision = Rate(len(answered) - len(wrong), len(answered))
    reached = [s for s in gold_turns(rows) if reaches_llm(s.row, "cascade")]
    llm = Rate(sum(intent_right(s.row.llm_intent, s.gold) for s in reached), len(reached))
    n_llm = sum(reaches_llm(s.row, "cascade") for s in rows)
    n = len(rows)
    rules = ["rules", f"answered {len(answered)}/{n}", precision.cell(), f"wrong {len(wrong)}"]
    model = ["llm", f"reached {n_llm}/{n}", llm.cell(), f"wrong {llm.n - llm.k}"]
    return _table(["tier", "share of turns", "precision or accuracy", "wrong"], [rules, model])


def mcnemar_lines(rows: Sequence[Scored]) -> list[str]:
    gold = gold_turns(rows)
    cascade = [intent_right(prediction(s.row, "cascade"), s.gold) for s in gold]
    always = [intent_right(prediction(s.row, "always_llm"), s.gold) for s in gold]
    b, c, p = mcnemar(cascade, always)
    return [
        f"- b (cascade right, always-LLM wrong): {b}",
        f"- c (always-LLM right, cascade wrong): {c}",
        f"- exact p: {p:.4f} over {len(gold)} gold-intent turns",
    ]


def _speed(name: str, cascade: float, always: float) -> str:
    word = (
        "same" if abs(cascade - always) < SAME_MS else ("faster" if cascade < always else "slower")
    )
    return f"- {name}: {word} ({cascade:.0f} ms vs {always:.0f} ms)"


def verdict_lines(rows: Sequence[Scored]) -> list[str]:
    ms = {c: [turn_ms(s.row, c) for s in rows] for c in ("cascade", "always_llm")}
    cascade, always = _intent_rate(rows, "cascade"), _intent_rate(rows, "always_llm")
    word = "equal or better" if cascade.k >= always.k else "worse"
    return [
        _speed("median", latency(ms["cascade"]).p50, latency(ms["always_llm"]).p50),
        _speed("mean", _mean(ms["cascade"]), _mean(ms["always_llm"])),
        f"- intent accuracy: {word} ({cascade.k}/{cascade.n} vs {always.k}/{always.n})",
    ]


def pattern_table(rows: Sequence[Scored]) -> list[str]:
    answered, wrong = _rules_answers(rows)
    count = Counter(str(s.row.rules_pattern) for s in answered)
    bad = Counter(str(s.row.rules_pattern) for s in wrong)
    by_pattern = [[k, str(count[k]), str(bad[k])] for k in sorted(count)]
    why = Counter(str(s.row.rules_reason) for s in rows if s.row.rules_outcome == "abstained")
    return [
        *_table(["pattern", "answered", "wrong"], by_pattern),
        "", "### Abstain reasons", "",
        *_table(["reason", "count"], [[k, str(v)] for k, v in sorted(why.items())]),
        "", "### Wrong answers", "",
        *_table(["case", "pattern"], [[s.row.case_id, str(s.row.rules_pattern)] for s in wrong]),
    ]  # fmt: skip


def _prf_cells(prf: PRF | None) -> str:
    if prf is None:
        return "-"
    return f"{prf.precision:.2f} / {prf.recall:.2f} / {prf.f1:.2f}"


def _per_intent(rows: Sequence[Scored]) -> list[str]:
    tables = {c: per_intent(pairs(rows, c)) for c in ("always_llm", "cascade")}
    names = sorted(tables["always_llm"].keys() | tables["cascade"].keys())
    body = []
    for name in names:
        found = [t[name] for t in tables.values() if name in t]
        body.append(
            [name, str(found[0].support), *(_prf_cells(t.get(name)) for t in tables.values())]
        )
    f1 = ", ".join(f"{c} {macro_f1(t):.3f}" for c, t in tables.items())
    head = ["intent", "support", "always_llm P/R/F1", "cascade P/R/F1"]
    return [*_table(head, body), "", f"macro-F1: {f1}"]


def _confusion(rows: Sequence[Scored]) -> list[str]:
    cells = confusion(pairs(rows, "cascade"))
    gold = sorted({g for g, _ in cells})
    predicted = sorted({p for _, p in cells})
    body = [[g, *(str(cells.get((g, p), 0)) for p in predicted)] for g in gold]
    return _table(["gold / predicted", *predicted], body)


def _out_of_scope(rows: Sequence[Scored]) -> list[str]:
    scores = {c: out_of_scope(pairs(rows, c)) for c in ("always_llm", "cascade")}
    body = [[c, f"{s.precision:.2f}", f"{s.recall:.2f}", str(s.support)] for c, s in scores.items()]
    return _table(["config", "precision", "recall", "support"], body)


def intent_section(rows: Sequence[Scored]) -> list[str]:
    """Sections 6 to 8, with their headings, so the three tables stay together."""
    return [
        "## Per intent", "", *_per_intent(rows), "",
        "## Confusion matrix (cascade)", "", *_confusion(rows), "",
        "## Out of scope", "", *_out_of_scope(rows),
    ]  # fmt: skip


def _groups(rows: Sequence[Scored]) -> dict[str, list[Scored]]:
    groups: dict[str, list[Scored]] = defaultdict(list)
    for s in gold_turns(rows):
        groups[f"split: {s.row.split}"].append(s)
        groups[f"language: {s.language}"].append(s)
        for tag in s.tags:
            groups[f"tag: {tag}"].append(s)
    return groups


def _shown(name: str, members: Sequence[Scored]) -> bool:
    if not name.startswith("tag: "):
        return True
    return len(members) >= MIN_TAG_TURNS or name == "tag: balance_both_sides"


def breakdown_table(rows: Sequence[Scored]) -> list[str]:
    body = []
    for name, members in sorted(_groups(rows).items()):
        if _shown(name, members):
            rates = [_intent_rate(members, c) for c in CONFIGS]
            body.append([name, str(len(members)), *(f"{r.k}/{r.n}" for r in rates)])
    return _table(["group", "gold-intent turns", *CONFIGS], body)


def no_intent_table(rows: Sequence[Scored]) -> list[str]:
    turns = [s for s in rows if s.gold.intent is None]
    body = []
    for config in CONFIGS:
        picks = (prediction(s.row, config) for s in turns)
        counts = Counter("no prediction" if p is None else FAMILIES[p] for p in picks)
        listed = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
        body.append([config, str(len(turns)), listed])
    return _table(["config", "turns", "predicted family counts"], body) if turns else ["none"]

"""Experiment B gate on synthetic facts: answer rule, threshold choice, cross-fit, the gate.
No file here holds a sentence; a fact is a label, two floats and a lexicon reading."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest
from eval.shortcut_gate import Fact, answer, choose, decide, halves, load_facts, main, render, score


def fact(n: int, **kw: Any) -> Fact:
    base: dict[str, Any] = {
        "case_id": f"tr-{n:04d}", "group_id": "g1", "gold_intent": "add_credit",
        "gold_ask_for": None, "label": "entry", "top1": 0.9, "margin": 0.05, "lexicon": "credit",
    }  # fmt: skip
    renamed = {"group": "group_id", "intent": "gold_intent"}
    return Fact(**(base | {renamed.get(k, k): v for k, v in kw.items()}))


def many(count: int, **kw: Any) -> list[Fact]:
    return [fact(n, **kw) for n in range(count)]


def test_answer_rules() -> None:
    assert answer(fact(1, lexicon=None), 0.5, 0.0) is None
    assert answer(fact(1), 0.5, 0.0) == "add_credit"
    assert answer(fact(1, lexicon="payment"), 0.5, 0.0) == "add_payment"
    assert answer(fact(1, label="add_customer"), 0.5, 0.0) is None
    assert answer(fact(1, label="balance"), 0.5, 0.0) == "balance"
    assert answer(fact(1), 0.92, 0.0) is None
    assert answer(fact(1), 0.5, 0.06) is None


def test_choose_maximizes_coverage_at_95_percent() -> None:
    sure = many(60, top1=0.95)  # right family and intent
    shaky = [fact(100 + n, top1=0.7, label="balance", intent="balance") for n in range(40)]
    picked = choose([*sure, *shaky])
    assert picked is not None and picked.min_top1 <= 0.7 and picked.answered == 100
    wrong = [fact(200 + n, top1=0.6, label="balance", intent="undo_last") for n in range(40)]
    firm = choose([*sure, *wrong])
    assert firm is not None and firm.answered == 60 and firm.min_top1 > 0.6


def test_choose_needs_the_intent_bar_too() -> None:
    right = many(90, top1=0.95)
    swapped = [fact(100 + n, top1=0.8, intent="add_payment") for n in range(10)]  # family ok only
    picked = choose([*right, *swapped])
    assert picked is not None and picked.answered == 90
    assert score([*right, *swapped], 0.5, 0.0).family_right == 100


def test_choose_is_none_when_nothing_qualifies() -> None:
    assert choose(many(10, intent="balance")) is None


def test_cross_fit_scores_each_half_with_the_others_thresholds() -> None:
    a = many(10, group="a", top1=0.9)
    a += [fact(30 + n, group="a", top1=0.6, intent="undo_last") for n in range(10)]
    b = [fact(50 + n, group="b", top1=0.7) for n in range(10)]
    assert halves([*a, *b]) == (a, b)
    decision = decide([*a, *b])
    # fit on a (top1 0.9) answers nothing in b; fit on b (top1 0.7) answers a's ten, not its 0.6s
    assert (decision.dev.n, decision.dev.answered, decision.dev.family_right) == (30, 10, 10)


def _two_groups(answered: int, wrong_family: int, wrong_intent: int) -> list[Fact]:
    """Groups a and b alike: some answered facts and the rest abstaining (top1 below the grid)."""
    out: list[Fact] = []
    for g, group in enumerate(("a", "b")):
        base = g * 1000
        out += [fact(base + n, group=group) for n in range(answered // 2)]
        out += [
            fact(base + 300 + n, group=group, intent="undo_last") for n in range(wrong_family // 2)
        ]
        out += [
            fact(base + 400 + n, group=group, intent="add_payment")
            for n in range(wrong_intent // 2)
        ]
        quiet = 100 - answered - wrong_family - wrong_intent
        out += [fact(base + 500 + n, group=group, top1=0.1) for n in range(quiet // 2)]
    return out


def test_gate_needs_both_numbers() -> None:
    assert decide(_two_groups(40, 2, 0)).passed  # 95.2% right at 42% coverage
    low = decide(_two_groups(38, 2, 0))  # 95% right at 40% coverage
    assert low.passed
    assert not decide(_two_groups(36, 2, 0)).passed  # 94.7% right, 38% coverage
    assert not decide(_two_groups(30, 0, 0)).passed  # perfect but 30% coverage
    assert not decide(_two_groups(40, 0, 6)).passed  # family 100%, exact intent 87%


def test_report_and_decision_are_deterministic(tmp_path: Path) -> None:
    facts = _two_groups(40, 2, 0)
    path = tmp_path / "facts.jsonl"
    path.write_text("".join(json.dumps(asdict(f)) + "\n" for f in facts), encoding="utf-8")
    runs = []
    for name in ("one", "two"):
        report, decision = tmp_path / f"{name}.md", tmp_path / f"{name}.json"
        assert main([str(path), "--report", str(report), "--decision", str(decision)]) == 0
        runs.append((report.read_text(encoding="utf-8"), decision.read_text(encoding="utf-8")))
    assert runs[0] == runs[1]
    assert runs[0][0].startswith("# Experiment B: embedding shortcut")
    assert "PASSED" in runs[0][0] and "held-out used: no" in runs[0][0]
    keys = json.loads(runs[0][1]).keys()
    assert sorted(keys) == list(keys) and "dev_intent_accuracy" in keys
    assert runs[0][1].endswith("}\n")
    assert render(facts, decide(facts)) == runs[0][0]


def test_load_facts_names_the_bad_line(tmp_path: Path) -> None:
    path = tmp_path / "facts.jsonl"
    path.write_text('{"case_id": "x"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        load_facts(path)

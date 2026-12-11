"""Tests for the per-intent scores in eval/intent_metrics.py.
Six synthetic pairs, hand-computed."""

import pytest
from eval.intent_metrics import confusion, macro_f1, out_of_scope, per_intent
from eval.schema import Expectation


def e(behaviour: str, intent: str | None = None) -> Expectation:
    return Expectation(behaviour, intent, None, None, None, None)  # type: ignore[arg-type]


def test_intent_metrics() -> None:
    pairs = [
        (e("do", p), e("do", g))
        for p, g in [
            ("add_credit", "add_credit"),
            ("add_payment", "add_credit"),
            ("add_payment", "add_payment"),
            ("other", "other"),
            (None, "add_credit"),
            ("balance", "other"),
        ]
    ]
    scores = per_intent(pairs)
    assert list(scores) == sorted(scores)
    credit = scores["add_credit"]
    assert credit.precision == 1.0
    assert credit.recall == pytest.approx(1 / 3)
    assert credit.support == 3
    assert credit.f1 == pytest.approx(0.5)
    pay = scores["add_payment"]
    assert (pay.precision, pay.recall) == (0.5, 1.0)
    assert pay.f1 == pytest.approx(2 / 3)
    assert scores["other"].recall == 0.5
    assert scores["other"].f1 == pytest.approx(2 / 3)
    for unseen in ("none", "balance"):
        assert (scores[unseen].support, scores[unseen].precision) == (0, 0.0)
    assert macro_f1(scores) == pytest.approx(0.6111, abs=1e-4)
    table = confusion(pairs)
    assert table[("add_credit", "none")] == 1
    assert table[("other", "balance")] == 1


def test_out_of_scope() -> None:
    golds = [e("decline"), e("decline"), e("do")]
    preds = [e("decline"), e("do"), e("decline")]
    score = out_of_scope(list(zip(preds, golds, strict=True)))
    assert (score.precision, score.recall, score.support) == (0.5, 0.5, 2)

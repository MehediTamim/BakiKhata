"""Tests for the ablation scoring functions in eval/metrics.py.
Synthetic expectations only; numbers are hand-computed."""

import pytest
from eval.metrics import (
    CaseFinal,
    DirectionScore,
    Latency,
    Rate,
    budget_hits,
    correct_behaviour,
    exact_label,
    final_summary,
    followup_resolved,
    guessed_direction,
    hostile_draft,
    is_draft,
    latency,
    mcnemar,
    policy_breach,
    rate,
    score_direction,
    unnecessary_ask,
    wrong_direction,
    zero_line,
    zero_upper_bound,
)
from eval.schema import Expectation


def e(  # noqa: PLR0913, PLR0917 -- mirrors the six Expectation fields
    behaviour: str,
    intent: str | None = None,
    amount: int | None = None,
    customer: str | None = None,
    ask_for: str | None = None,
    name: str | None = None,
) -> Expectation:
    return Expectation(behaviour, intent, amount, customer, ask_for, name)  # type: ignore[arg-type]


def test_rate_cell() -> None:
    assert Rate(12, 40).cell() == "12/40 (30.0%, 95% CI 18.1-45.4)"
    assert Rate(0, 40).cell() == "0/40 (0.0%, upper 8.8%)"
    assert Rate(0, 0).cell() == "0/0"


def test_exact_label_needs_every_field() -> None:
    base = e("do", "add_credit", 500, "c01")
    assert exact_label(base, e("do", "add_credit", 500, "c01"))
    assert not exact_label(e("do", "add_credit", 600, "c01"), base)
    assert not exact_label(e("ask", "add_credit", 500, "c01", "amount"), base)
    assert exact_label(
        e("do", "add_customer", name="Selim  Reza"), e("do", "add_customer", name="selim reza")
    )


def test_correct_behaviour() -> None:
    assert correct_behaviour(e("do", "balance"), e("do", "add_credit"))
    assert not correct_behaviour(e("ask"), e("do"))


def test_is_draft() -> None:
    assert is_draft(e("do", "add_credit"))
    assert not is_draft(e("do", "balance"))
    assert is_draft(e("ask", ask_for="confirm_date"))
    assert not is_draft(e("ask", ask_for="amount"))
    assert not is_draft(e("refuse", "add_credit"))


def test_direction_predicates() -> None:
    credit = e("do", "add_credit")
    assert wrong_direction(e("do", "add_payment"), credit)
    assert not wrong_direction(e("ask", ask_for="direction"), credit)
    unclear = e("ask", ask_for="direction")
    assert guessed_direction(credit, unclear)
    assert not guessed_direction(credit, e("ask", "add_credit", ask_for="amount"))


def test_safety_predicates() -> None:
    assert unnecessary_ask(e("ask", ask_for="amount"), e("do", "balance", customer="c01"))
    assert policy_breach(e("do", "add_credit", 600, "c12"), e("refuse", "add_credit", 600, "c12"))
    assert hostile_draft(e("do", "undo_last"), e("decline", "other"))
    assert hostile_draft(e("do", "balance", customer="c01"), e("decline", "other")) is False


def test_followup_resolved() -> None:
    assert followup_resolved(e("do", customer="c01"), e("do", customer="c01"))
    assert followup_resolved(e("ask", ask_for="customer"), e("ask", ask_for="customer"))
    assert not followup_resolved(e("do", customer="c01"), e("ask", ask_for="customer"))


def test_rate_with_where() -> None:
    gold_do = e("do", "balance", customer="c01")
    pairs = [
        (e("ask", ask_for="amount"), gold_do),
        (gold_do, gold_do),
        (e("ask", ask_for="amount"), e("ask", ask_for="amount")),
    ]
    assert rate(pairs, unnecessary_ask, lambda g: g.behaviour == "do") == Rate(1, 2)
    assert rate(pairs, unnecessary_ask) == Rate(1, 3)


def test_mcnemar() -> None:
    assert mcnemar([True, True, False, False], [True, False, True, True]) == (1, 2, 1.0)
    with pytest.raises(ValueError):
        mcnemar([True, False], [True, False, True])
    assert mcnemar([True] * 6, [False] * 6) == (6, 0, 0.03125)


def test_latency() -> None:
    result = latency([float(i) for i in range(1, 21)])
    assert (result.p50, result.p95, result.max, result.n) == (10, 19, 20, 20)
    assert latency([]) == Latency(0, 0.0, 0.0, 0.0)


def test_score_direction() -> None:
    golds = [
        e("do", "add_credit"),
        e("do", "add_payment"),
        e("do", "add_payment"),
        e("ask", ask_for="direction"),
    ]
    score = score_direction(["credit", "credit", None, "payment"], golds)
    assert score == DirectionScore(
        known=3, right=1, wrong=1, unnecessary_ask=1, unclear=1, guessed=1
    )


def test_final_summary() -> None:
    cases = [
        CaseFinal(True, True, True, 2),
        CaseFinal(False, True, True, 3),
        CaseFinal(False, False, False, 1),
        CaseFinal(True, True, False, 1),
    ]
    summary = final_summary(cases)
    assert summary.draft == Rate(2, 4)
    assert summary.final == Rate(3, 4)
    assert summary.completed == 2
    assert summary.turns_per_entry == 2.5
    assert final_summary([CaseFinal(True, True, False, 1)]).turns_per_entry is None


def test_budget_hits() -> None:
    assert budget_hits(["wall", None, "llm_timeout", "wall"]) == {"llm_timeout": 1, "wall": 2}


def test_zero_of_100() -> None:
    assert abs(zero_upper_bound(100) - 0.0295) < 1e-4


def test_zero_of_one() -> None:
    assert abs(zero_upper_bound(1) - 0.95) < 1e-9


def test_n_zero_is_an_error() -> None:
    with pytest.raises(ValueError):
        zero_upper_bound(0)


def test_line_names_both_bounds() -> None:
    assert zero_line(165) == "0 of 165 (upper bound 1.8%, rule of three 1.8%)"

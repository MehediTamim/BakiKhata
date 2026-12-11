"""Router predictions per configuration, gold families and the case-row join."""

from collections.abc import Callable
from pathlib import Path

import pytest
from eval.load import load_cases
from eval.router_rows import RouterRow
from eval.router_scores import (
    family_right,
    gold_family,
    intent_right,
    join_router,
    prediction,
    reaches_llm,
    turn_ms,
    turn_tokens,
)
from eval.schema import Expectation


def row(rules: str | None = None, llm: str | None = "balance", llm_ms: float = 3000.0) -> RouterRow:
    return RouterRow(
        "ho-0001", "heldout", 0, "answered" if rules else "abstained", rules,
        "p1" if rules else None, None if rules else "no_match",
        "valid_first" if llm else "timeout", llm, llm_ms, 60,
    )  # fmt: skip


def gold(
    behaviour: str = "do", intent: str | None = "balance", ask: str | None = None
) -> Expectation:
    return Expectation(behaviour, intent, None, None, ask, None)  # type: ignore[arg-type]


def test_config_predictions() -> None:
    answered, abstained, timed_out = row("add_credit"), row(), row(llm=None)
    assert prediction(answered, "always_llm") == "balance"
    assert prediction(answered, "rules_only") == "add_credit"
    assert prediction(answered, "cascade") == "add_credit"
    assert prediction(abstained, "rules_only") is None
    assert prediction(abstained, "cascade") == "balance"
    assert prediction(timed_out, "cascade") is None


def test_unknown_config_is_refused() -> None:
    with pytest.raises(ValueError, match="config"):
        prediction(row(), "nope")


@pytest.mark.parametrize(
    ("expect", "family"),
    [
        (gold("ask", None, "direction"), "entry"),
        (gold("ask", None, "intent"), "none"),
        (gold("decline", "other"), "other"),
        (gold(intent="add_payment"), "entry"),
        (gold(intent="list_dues"), "read"),
        (gold("do", "undo_last"), "reversal"),
        (gold("do", "add_customer"), "add_customer"),
    ],
)
def test_gold_family(expect: Expectation, family: str) -> None:
    assert gold_family(expect) == family


def test_direction_unclear_gold_counts_entry_family() -> None:
    unclear = gold("ask", None, "direction")
    assert family_right("add_payment", unclear)
    assert not intent_right("add_payment", unclear)


def test_unclear_prediction_is_the_none_family() -> None:
    assert family_right("unclear", gold("ask", None, "intent"))
    assert not family_right(None, gold())


def test_rules_answer_on_a_no_intent_turn_is_wrong() -> None:
    assert not intent_right("balance", gold("ask", None, "intent"))
    assert not family_right("balance", gold("ask", None, "intent"))


def test_cascade_time_and_tokens_are_zero_on_rules_turns() -> None:
    answered, abstained = row("add_credit"), row()
    assert turn_ms(answered, "cascade") == 0.0
    assert turn_tokens(answered, "cascade") == 0
    assert (turn_ms(abstained, "cascade"), turn_tokens(abstained, "cascade")) == (3000.0, 60)
    assert turn_ms(answered, "always_llm") == 3000.0
    assert turn_ms(answered, "rules_only") == 0.0
    assert [reaches_llm(answered, c) for c in ("always_llm", "rules_only", "cascade")] == [
        True,
        False,
        False,
    ]


def test_join_names_the_missing_case(line: Callable[..., str], write: Callable[..., Path]) -> None:
    cases = load_cases(write(line(id="ho-0001"), line(id="ho-0002")), frozenset({"c01"}))
    with pytest.raises(ValueError, match="run incomplete: ho-0002"):
        join_router({"heldout": cases}, [row()])


def test_join_carries_language_and_tags(
    line: Callable[..., str], write: Callable[..., Path]
) -> None:
    cases = load_cases(write(line(id="ho-0001", language="banglish")), frozenset({"c01"}))
    [scored] = join_router({"heldout": cases}, [row()])
    assert (scored.language, scored.tags) == ("banglish", frozenset({"clean"}))

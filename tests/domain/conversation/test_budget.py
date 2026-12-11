import pytest

from bakikhata.domain.conversation.budget import Budget, Exceeded, check_wall
from bakikhata.domain.settings import BudgetLimits

LIMITS = BudgetLimits()


@pytest.mark.parametrize(
    ("spend", "limit"),
    [("spend_llm_call", "llm_calls"), ("spend_retry", "retries")],
)
def test_first_spend_allowed_second_exceeded(spend: str, limit: str) -> None:
    first = getattr(Budget(LIMITS), spend)()
    assert isinstance(first, Budget)
    assert getattr(first, spend)() == Exceeded(limit)  # type: ignore[arg-type]


def test_spending_returns_a_new_budget_and_leaves_the_old_one() -> None:
    start = Budget(LIMITS)
    after = start.spend_llm_call()
    assert start.llm_calls == 0
    assert isinstance(after, Budget)
    assert after.llm_calls == 1


def test_counters_are_independent() -> None:
    after = Budget(LIMITS).spend_llm_call()
    assert isinstance(after, Budget)
    assert isinstance(after.spend_retry(), Budget)


def test_larger_limits_allow_more_calls() -> None:
    budget = Budget(BudgetLimits(max_llm_calls=2))
    once = budget.spend_llm_call()
    assert isinstance(once, Budget)
    assert isinstance(once.spend_llm_call(), Budget)


@pytest.mark.parametrize(
    ("elapsed", "lane", "expected"),
    [
        (10.0, "text", None),
        (10.01, "text", Exceeded("wall")),
        (20.0, "voice", None),
        (20.01, "voice", Exceeded("wall")),
        (12.0, "voice", None),
    ],
    ids=["text-at", "text-over", "voice-at", "voice-over", "voice-text-limit-not-used"],
)
def test_check_wall(elapsed: float, lane: str, expected: Exceeded | None) -> None:
    assert check_wall(elapsed, lane, LIMITS) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize("elapsed", [float("nan"), -0.5], ids=["nan", "negative"])
def test_check_wall_rejects_unusable_elapsed(elapsed: float) -> None:
    assert check_wall(elapsed, "text", LIMITS) == Exceeded("wall")


def test_unknown_lane_raises() -> None:
    with pytest.raises(ValueError, match="lane"):
        check_wall(1.0, "sms", LIMITS)  # type: ignore[arg-type]


@pytest.mark.parametrize("field", ["llm_calls", "retries"])
def test_negative_count_raises(field: str) -> None:
    with pytest.raises(ValueError, match=field):
        Budget(LIMITS, **{field: -1})


def test_budget_has_no_followup_counter() -> None:
    # The dialogue state's followups_used is the one counter.
    assert not hasattr(Budget(LIMITS), "followups")
    assert not hasattr(Budget(LIMITS), "spend_followup")

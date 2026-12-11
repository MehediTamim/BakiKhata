import pytest

from bakikhata.domain.khata.policy import (
    Allowed,
    Blocked,
    Category,
    OverLimit,
    PolicyVerdict,
    check_credit,
    near_limit,
)
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import CreditLimits

LIMITS = CreditLimits()


@pytest.mark.parametrize(
    ("category", "outstanding", "requested", "expected"),
    [
        (Category.REGULAR, 3_000, 1_000, Allowed()),
        (Category.REGULAR, 4_000, 1_000, Allowed()),
        (Category.REGULAR, 4_500, 1_000, OverLimit(Taka(5_000), Taka(4_500), Taka(1_000))),
        (Category.BLOCKED, 0, 100, Blocked()),
        (Category.NEW, 0, 1_000, Allowed()),
        (Category.NEW, 0, 1_001, OverLimit(Taka(1_000), Taka(0), Taka(1_001))),
        (Category.NEW, -200, 1_200, Allowed()),
    ],
    ids=["under", "exactly-at", "over", "blocked-zero", "new-at-1000", "new-over", "advance"],
)
def test_check_credit_against_category_limit(
    category: Category, outstanding: int, requested: int, expected: PolicyVerdict
) -> None:
    assert check_credit(category, Taka(outstanding), Taka(requested), LIMITS) == expected


@pytest.mark.parametrize(
    ("outstanding", "expected"),
    [(3_950, False), (4_000, True), (5_000, True)],
    ids=["79-percent", "80-percent", "at-limit"],
)
def test_near_limit_from_eighty_percent(outstanding: int, expected: bool) -> None:
    assert near_limit(Category.REGULAR, Taka(outstanding), LIMITS) is expected


@pytest.mark.parametrize(
    ("outstanding", "expected"),
    [(799, False), (800, True)],
    ids=["79.9-percent", "80-percent"],
)
def test_near_limit_uses_the_new_customer_limit(outstanding: int, expected: bool) -> None:
    assert near_limit(Category.NEW, Taka(outstanding), LIMITS) is expected


@pytest.mark.parametrize(
    ("outstanding", "expected"),
    [(3_000, True), (0, False), (-200, False)],
    ids=["owes", "zero", "advance"],
)
def test_blocked_customer_is_flagged_when_owing_anything(outstanding: int, expected: bool) -> None:
    assert near_limit(Category.BLOCKED, Taka(outstanding), LIMITS) is expected

import dataclasses

from bakikhata.domain.conversation.guards.credit_limit import check_limit
from bakikhata.domain.conversation.guards.result import Pass, Refuse
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Blocked, Category, OverLimit
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import Settings
from tests.domain.conversation.guards.entry_builders import check_for


def test_limit_refuses_credit_over_category_limit() -> None:
    result = check_limit(check_for(EntryKind.CREDIT, 4_500), Settings())
    assert result == Refuse(OverLimit(Taka(5_000), Taka(800), Taka(4_500)))


def test_limit_allows_exactly_the_limit() -> None:
    assert check_limit(check_for(EntryKind.CREDIT, 4_200), Settings()) == Pass()


def test_new_customer_has_the_smaller_limit() -> None:
    check = dataclasses.replace(check_for(EntryKind.CREDIT, 300), category=Category.NEW)
    assert isinstance(check_limit(check, Settings()), Refuse)


def test_blocked_gets_no_credit_but_may_pay() -> None:
    credit = dataclasses.replace(check_for(EntryKind.CREDIT, 1), category=Category.BLOCKED)
    payment = dataclasses.replace(check_for(EntryKind.PAYMENT, 100), category=Category.BLOCKED)
    assert check_limit(credit, Settings()) == Refuse(Blocked())
    assert check_limit(payment, Settings()) == Pass()


def test_a_payment_is_never_refused_by_the_limit() -> None:
    assert check_limit(check_for(EntryKind.PAYMENT, 9_000), Settings()) == Pass()

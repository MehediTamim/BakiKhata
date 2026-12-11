"""Tests for the required-fields guard: customer, then direction, then amount."""

from dataclasses import replace

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.required_fields import check_required
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.money import Taka
from tests.domain.conversation.dialogue_builders import NO_CUSTOMER, NO_DIRECTION, PENDING


def test_asks_customer_first() -> None:
    nothing = replace(NO_CUSTOMER, kind=None, amount=None)
    assert check_required(nothing) == AskFor(AskField.CUSTOMER)


def test_asks_direction_when_customer_known() -> None:
    assert check_required(replace(NO_DIRECTION, amount=None)) == AskFor(AskField.DIRECTION)


def test_asks_amount_last() -> None:
    assert check_required(PENDING) == AskFor(AskField.AMOUNT)


def test_settle_needs_no_amount() -> None:
    assert check_required(replace(PENDING, settle_in_full=True)) == Pass()


def test_complete_pending_passes() -> None:
    assert check_required(replace(PENDING, amount=Taka(500))) == Pass()

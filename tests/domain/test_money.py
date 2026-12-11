import dataclasses
import operator
from collections.abc import Callable

import pytest
from hypothesis import given
from hypothesis import strategies as st

from bakikhata.domain.money import Taka


def test_adds_two_amounts() -> None:
    assert Taka(500) + Taka(200) == Taka(700)


def test_subtraction_can_go_negative_for_an_advance() -> None:
    assert Taka(500) - Taka(700) == Taka(-200)


def test_orders_by_value() -> None:
    assert Taka(1_000) > Taka(999)


@pytest.mark.parametrize("bad", [5.0, True, "500", None], ids=["float", "bool", "str", "none"])
def test_rejects_non_integer_value(bad: object) -> None:
    with pytest.raises(TypeError):
        Taka(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("op", [operator.add, operator.sub], ids=["add", "sub"])
def test_refuses_arithmetic_with_a_bare_int(op: Callable[[object, object], object]) -> None:
    with pytest.raises(TypeError):
        op(Taka(500), 200)


def test_is_immutable() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        Taka(1).value = 2  # type: ignore[misc]


@given(st.integers(), st.integers())
def test_add_then_subtract_returns_the_original(a: int, b: int) -> None:
    assert (Taka(a) + Taka(b)) - Taka(b) == Taka(a)

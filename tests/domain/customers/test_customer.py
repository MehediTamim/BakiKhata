"""Tests for Name parsing and the Customer value object.
Names are letters and single spaces only; anything else is a value, not an exception."""

from typing import Literal

import pytest

from bakikhata.domain.customers.customer import Customer, CustomerId, InvalidName, Name
from bakikhata.domain.khata.policy import Category


@pytest.mark.parametrize("raw", ["করিম", "Karim", "বড় রহিম", "কৃষ্ণ", "ড়াম"])
def test_name_parse_accepts_letters_and_marks(raw: str) -> None:
    assert Name.parse(raw, 30) == Name(raw)


def test_name_parse_trims_and_collapses_spaces() -> None:
    assert Name.parse("  বড়   রহিম ", 30) == Name("বড় রহিম")


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("", "empty"),
        ("   ", "empty"),
        ("করিম2", "not_letters"),
        ("করিম১", "not_letters"),
        ("করিম‍রহিম", "not_letters"),
        ("করিম!", "not_letters"),
        ("করিম৳", "not_letters"),
        ("ক" * 31, "too_long"),
    ],
)
def test_name_parse_rejects_digits_and_overlong(
    raw: str, reason: Literal["empty", "too_long", "not_letters"]
) -> None:
    assert Name.parse(raw, 30) == InvalidName(reason)


def test_name_parse_accepts_exactly_max_chars() -> None:
    assert Name.parse("ক" * 30, 30) == Name("ক" * 30)


def test_customer_holds_its_fields() -> None:
    customer = Customer(
        CustomerId("c1"), Name("করিম"), ("karim",), None, "01711000000", Category.NEW
    )
    assert customer.spellings == ("karim",)
    assert customer.category is Category.NEW


@pytest.mark.parametrize("raw", ["মামা", "ভাই", "bhai saheb"])
def test_name_made_only_of_honorifics_is_empty(raw: str) -> None:
    assert Name.parse(raw, 30) == InvalidName("empty")

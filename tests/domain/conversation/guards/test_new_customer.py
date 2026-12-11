"""Tests for the new-customer checks: a proper full name first, then a usable category."""

import pytest

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.new_customer import CustomerReady, check_new_customer
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.khata.policy import Category

BOOK = CustomerBook(
    (
        Customer(CustomerId("c01"), Name("করিম"), (), None, None, Category.REGULAR),
        Customer(CustomerId("c02"), Name("রহিম"), (), None, None, Category.REGULAR),
    )
)
NEW, REGULAR = Category.NEW, Category.REGULAR


@pytest.mark.parametrize(
    ("name", "category", "expected"),
    [
        ("করিম", REGULAR, AskField.FULL_NAME),
        ("করিম ভাই", NEW, AskField.FULL_NAME),
        ("রুবেল2", REGULAR, AskField.FULL_NAME),
        ("র" * 31, NEW, AskField.FULL_NAME),
        ("রহিম ভাই", NEW, AskField.FULL_NAME),
        (None, NEW, AskField.FULL_NAME),
        ("", NEW, AskField.FULL_NAME),
        ("রুবেল", None, AskField.CATEGORY),
        ("রুবেল", Category.BLOCKED, AskField.CATEGORY),
    ],
    ids=["duplicate", "duplicate-honorific", "digits", "too-long", "duplicate-after-honorific",
         "no-name", "empty-name", "no-category", "blocked"],
)  # fmt: skip
def test_new_customer_checks(
    name: str | None, category: Category | None, expected: AskField
) -> None:
    assert check_new_customer(name, category, BOOK, 30) == AskFor(expected)


def test_a_full_name_and_a_category_is_ready() -> None:
    ready = check_new_customer("সালমা আক্তার", REGULAR, BOOK, 30)
    assert ready == CustomerReady(Name("সালমা আক্তার"), REGULAR)

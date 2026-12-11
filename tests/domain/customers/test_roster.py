"""Tests for the shop book: the roster plus customers added in conversation, and the next id."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.customers.customer_book import CustomerBook, Found
from bakikhata.domain.customers.honorifics import fold
from bakikhata.domain.customers.roster import next_customer_id, shop_book
from bakikhata.domain.khata.entry import CustomerAdded, EntryId
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.language.normalize import normalize
from bakikhata.infrastructure.storage.roster_file import load_roster

SHOP = Path(__file__).parents[3] / "eval" / "cases" / "shop.json"
ROSTER = load_roster(SHOP, 30)


def _customer(cid: str, name: str = "করিম") -> Customer:
    return Customer(CustomerId(cid), Name(name), (), None, None, Category.REGULAR)


def _added(cid: str, name: str, category: Category = Category.NEW) -> CustomerAdded:
    return CustomerAdded(
        EntryId("e1"), datetime(2026, 12, 11, tzinfo=UTC), CustomerId(cid), name, category, "d1", ""
    )


def _forms(customer: Customer) -> list[str]:
    forms = [customer.name.value, *customer.spellings]
    return [*forms, customer.nickname] if customer.nickname else forms


def _owners_of(form: str) -> list[Customer]:
    key = fold(form)
    return [c for c in ROSTER if key in map(fold, _forms(c))]


def test_every_roster_form_survives_normalize() -> None:
    book = CustomerBook(ROSTER)
    checked = 0
    for customer in ROSTER:
        for form in _forms(customer):
            if len(_owners_of(form)) != 1:
                continue
            checked += 1
            assert book.scan(normalize(form)) == Found(customer), form
    assert checked > len(ROSTER)


@pytest.mark.parametrize("text", ["Karim\u200b", "KARIM  ke 500 Tk.", "৫০০ টাকা", "tk.1500 baki"])
def test_fold_is_normalize(text: str) -> None:
    assert fold(text) == normalize(text)


def test_shop_book_adds_conversation_customers() -> None:
    book = shop_book((_customer("c01"),), (_added("c02", "সালমা", Category.REGULAR),))
    added = book.get(CustomerId("c02"))
    assert (added.name, added.spellings, added.nickname, added.phone) == (
        Name("সালমা"),
        (),
        None,
        None,
    )
    assert added.category is Category.REGULAR


def test_shop_book_refuses_an_added_id_clash() -> None:
    with pytest.raises(ValueError, match="c01"):
        shop_book((_customer("c01"),), (_added("c01", "সালমা"),))


def test_shop_book_keeps_a_roster_without_additions() -> None:
    assert shop_book((_customer("c01"),), ()).customers == (_customer("c01"),)


def test_next_customer_id_after_c12_is_c13() -> None:
    book = CustomerBook((_customer("c03"), _customer("c12", "রহিম")))
    assert next_customer_id(book) == CustomerId("c13")


def test_next_customer_id_on_empty_book_is_c01() -> None:
    assert next_customer_id(CustomerBook(())) == CustomerId("c01")


def test_next_customer_id_grows_past_two_digits() -> None:
    assert next_customer_id(CustomerBook((_customer("c99"),))) == CustomerId("c100")

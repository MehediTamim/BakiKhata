"""A customer's display name in replies: plain, or told apart when names clash."""

from bakikhata.domain.conversation.replies import customer_name
from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.khata.policy import Category


def _customer(cid: str, name: str, nickname: str | None, phone: str | None) -> Customer:
    return Customer(CustomerId(cid), Name(name), (), nickname, phone, Category.REGULAR)


def test_unique_name_is_shown_plain() -> None:
    karim = _customer("c01", "করিম", None, "01711111111")
    assert customer_name(karim, CustomerBook((karim,))) == "করিম"


def test_shared_name_uses_the_nickname() -> None:
    big = _customer("c01", "রহিম", "বড় রহিম", "01711111111")
    small = _customer("c02", "রহিম", "ছোট রহিম", "01722222222")
    book = CustomerBook((big, small))
    assert customer_name(big, book) == "বড় রহিম"
    assert customer_name(small, book) == "ছোট রহিম"


def test_shared_name_without_nickname_uses_last_three_phone_digits() -> None:
    one = _customer("c01", "রহিম", None, "01711111238")
    two = _customer("c02", "রহিম", None, "01722222999")
    assert customer_name(one, CustomerBook((one, two))) == "রহিম (২৩৮)"


def test_shared_name_with_no_nickname_or_phone_stays_plain() -> None:
    one = _customer("c01", "রহিম", None, None)
    two = _customer("c02", "রহিম", None, None)
    assert customer_name(one, CustomerBook((one, two))) == "রহিম"

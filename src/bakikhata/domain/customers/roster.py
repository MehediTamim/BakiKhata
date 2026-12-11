"""The shop's whole customer list: the roster file plus customers added by conversation.
Added customers come from khata lines, so a restart rebuilds the same book."""

import re

from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.khata.entry import CustomerAdded

_NUMBER = re.compile(r"[0-9]+$")
_MIN_DIGITS = 2


def shop_book(roster: tuple[Customer, ...], added: tuple[CustomerAdded, ...]) -> CustomerBook:
    """ValueError when an added id is already on the roster (two sources of truth disagree)."""
    known = {customer.id for customer in roster}
    customers = list(roster)
    for line in added:
        if line.customer in known:
            raise ValueError(f"customer id {line.customer} is already on the roster")
        known.add(line.customer)
        customers.append(Customer(line.customer, Name(line.name), (), None, None, line.category))
    return CustomerBook(tuple(customers))


def next_customer_id(book: CustomerBook) -> CustomerId:
    highest = max((_suffix(customer.id) for customer in book.customers), default=0)
    return CustomerId(f"c{highest + 1:0{_MIN_DIGITS}d}")


def _suffix(customer_id: CustomerId) -> int:
    found = _NUMBER.search(customer_id)
    return int(found.group()) if found else 0

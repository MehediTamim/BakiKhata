"""Checks a customer to be added from conversation: a proper full name, then a usable category.
A tap choice for the category: blocked is never offered to a customer who is just being added."""

from dataclasses import dataclass

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.customers.customer import Customer, InvalidName, Name
from bakikhata.domain.customers.customer_book import CustomerBook, DuplicateName
from bakikhata.domain.customers.roster import next_customer_id
from bakikhata.domain.khata.policy import Category


@dataclass(frozen=True, slots=True)
class CustomerReady:
    name: Name
    category: Category


def check_new_customer(
    name_text: str | None, category: Category | None, book: CustomerBook, max_chars: int
) -> AskFor | CustomerReady:
    name = _usable_name(name_text, book, max_chars)
    if name is None:
        return AskFor(AskField.FULL_NAME)
    if category is None or category is Category.BLOCKED:
        return AskFor(AskField.CATEGORY)
    return CustomerReady(name, category)


def _usable_name(name_text: str | None, book: CustomerBook, max_chars: int) -> Name | None:
    if name_text is None:
        return None
    name = Name.parse(name_text, max_chars)
    if isinstance(name, InvalidName):
        return None
    probe = Customer(next_customer_id(book), name, (), None, None, Category.NEW)
    return None if isinstance(book.add(probe), DuplicateName) else name

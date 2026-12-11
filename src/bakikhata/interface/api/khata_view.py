"""Khata lines and customers as the page's JSON models. The LineOut has no raw_input: what the
shopkeeper typed stays in the file."""

from datetime import tzinfo

from bakikhata.domain.conversation.replies import customer_name
from bakikhata.domain.customers.customer import Customer
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.khata.entry import Entry, Line
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.khata.policy import Category, near_limit
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import CreditLimits
from bakikhata.interface.api.schemas import CustomerOut, LineOut


def line_out(line: Line, book: CustomerBook, tz: tzinfo) -> LineOut:
    """An id the book does not know shows as the id itself."""
    known = {c.id: c for c in book.customers}.get(line.customer)
    name = customer_name(known, book) if known is not None else str(line.customer)
    at = line.at.astimezone(tz).isoformat()
    if isinstance(line, Entry):
        return LineOut(
            id=line.id,
            at=at,
            customer=line.customer,
            name=name,
            kind=line.kind.value,
            amount=line.amount.value,
            reverses=line.reverses,
            source=line.source,
        )
    return LineOut(
        id=line.id,
        at=at,
        customer=line.customer,
        name=name,
        kind="customer_added",
        amount=None,
        reverses=None,
        source=None,
    )


def _limit(category: Category, limits: CreditLimits) -> Taka:
    return {
        Category.REGULAR: limits.regular,
        Category.NEW: limits.new,
        Category.BLOCKED: limits.blocked,
    }[category]


def customer_out(
    customer: Customer, khata: Khata, book: CustomerBook, limits: CreditLimits
) -> CustomerOut:
    owed = khata.outstanding(customer.id)
    return CustomerOut(
        id=customer.id,
        name=customer_name(customer, book),
        category=customer.category.value,
        limit=_limit(customer.category, limits).value,
        outstanding=owed.value,
        near_limit=near_limit(customer.category, owed, limits),
    )

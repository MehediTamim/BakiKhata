"""Fixtures for the ablation runs: the eval shop as a customer book."""

from pathlib import Path

import pytest
from eval.load import load_shop

from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.interface.ablation.shop_state import to_customer


@pytest.fixture
def book() -> CustomerBook:
    shop = load_shop(Path("eval/cases/shop.json"))
    return CustomerBook(tuple(to_customer(c) for c in shop))

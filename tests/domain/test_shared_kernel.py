from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.policy import Category


def test_category_values_match_the_design() -> None:
    assert [c.value for c in Category] == ["regular", "new", "blocked"]


def test_customer_id_is_a_plain_string_at_runtime() -> None:
    assert CustomerId("c01") == "c01"

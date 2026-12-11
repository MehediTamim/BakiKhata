"""GET /api/customers: the shop book in order, with category, limit and what each owes."""

from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.interface.api.routes.customers import customer_routes
from tests.application.shop_fixtures import NOON, ROSTER, make_shop
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.interface.api.clients import client_for
from tests.interface.api.khata_kit import KARIM, add_customer, seeded

JOBEDA = ROSTER[5].id  # NEW, limit 1 000
BABUL = ROSTER[4].id  # BLOCKED


def _customers(store: InMemoryKhata) -> list[dict[str, object]]:
    client = client_for(customer_routes(make_shop(store=store)), lambda record: None)
    return client.get("/api/customers").json()  # type: ignore[no-any-return]


def _by_id(rows: list[dict[str, object]]) -> dict[object, dict[str, object]]:
    return {row["id"]: row for row in rows}


def test_customers_show_category_limit_and_outstanding() -> None:
    rows = _customers(InMemoryKhata())
    assert [row["id"] for row in rows] == [c.id for c in ROSTER]
    by_id = _by_id(rows)
    assert (by_id[KARIM]["category"], by_id[KARIM]["limit"], by_id[KARIM]["outstanding"]) == (
        "regular",
        5_000,
        0,
    )
    assert (by_id[JOBEDA]["category"], by_id[JOBEDA]["limit"]) == ("new", 1_000)
    assert (by_id[BABUL]["category"], by_id[BABUL]["limit"]) == ("blocked", 0)
    assert by_id[ROSTER[1].id]["name"] == "বড় রহিম"


def test_outstanding_and_near_limit_follow_the_khata() -> None:
    store = InMemoryKhata()
    seeded(store, (JOBEDA, EntryKind.CREDIT, 800, NOON), (KARIM, EntryKind.CREDIT, 100, NOON))
    by_id = _by_id(_customers(store))
    assert (by_id[JOBEDA]["outstanding"], by_id[JOBEDA]["near_limit"]) == (800, True)
    assert (by_id[KARIM]["outstanding"], by_id[KARIM]["near_limit"]) == (100, False)


def test_customer_added_by_conversation_is_listed() -> None:
    store = InMemoryKhata()
    add_customer(store, "c07", "জামাল", Category.REGULAR)
    rows = _customers(store)
    assert rows[-1] == {
        "id": "c07",
        "name": "জামাল",
        "category": "regular",
        "limit": 5_000,
        "outstanding": 0,
        "near_limit": False,
    }
    assert len(rows) == len(ROSTER) + 1

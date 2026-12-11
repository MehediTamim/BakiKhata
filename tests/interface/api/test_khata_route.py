"""GET /api/khata: newest first, local times, nicknames, startup notice, read-only."""

from dataclasses import replace
from pathlib import Path

from bakikhata.domain.conversation.replies_changes import TORN_NOTICE
from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from bakikhata.interface.api.routes.khata import khata_routes
from bakikhata.interface.api.startup import StartupReport
from tests.application.shop_fixtures import CHOTO_RAHIM, NOON, make_shop
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.interface.api.clients import client_for
from tests.interface.api.khata_kit import BORO_RAHIM, KARIM, add_customer, reverse, seeded

CLEAN = StartupReport(None, None)


def _get(store: InMemoryKhata | JsonlKhata, query: str = "", startup: StartupReport = CLEAN):  # type: ignore[no-untyped-def]
    client = client_for(khata_routes(make_shop(store=store), startup), lambda record: None)
    return client.get(f"/api/khata{query}")


def test_lines_come_newest_first_with_local_times() -> None:
    store = InMemoryKhata()
    seeded(store, (KARIM, EntryKind.CREDIT, 500, NOON), (KARIM, EntryKind.PAYMENT, 100, NOON))
    body = _get(store).json()
    assert [(line["kind"], line["amount"]) for line in body["lines"]] == [
        ("payment", 100),
        ("credit", 500),
    ]
    assert body["lines"][0]["at"].endswith("+06:00")
    assert body["lines"][0]["name"] == "করিম"


def test_limit_caps_the_lines_and_rejects_out_of_range() -> None:
    store = InMemoryKhata()
    seeded(store, *[(KARIM, EntryKind.CREDIT, 10 + n, NOON) for n in range(3)])
    assert len(_get(store, "?limit=2").json()["lines"]) == 2
    assert len(_get(store).json()["lines"]) == 3
    for bad in ("0", "501"):
        refused = _get(store, f"?limit={bad}")
        assert (refused.status_code, refused.json()["error"]) == (422, "bad_request")


def test_reversal_and_customer_added_rows() -> None:
    store = InMemoryKhata()
    add_customer(store, "c07", "জামাল", Category.NEW)
    khata = seeded(store, (KARIM, EntryKind.CREDIT, 500, NOON))
    credit = khata.lines[-1]
    reverse(store, credit.id)
    reversal, original, added = _get(store).json()["lines"]
    assert (reversal["kind"], reversal["amount"], reversal["reverses"]) == (
        "reversal",
        500,
        credit.id,
    )
    assert (original["kind"], original["reverses"], original["source"]) == ("credit", None, "text")
    assert added == {
        "id": added["id"],
        "at": added["at"],
        "customer": "c07",
        "name": "জামাল",
        "kind": "customer_added",
        "amount": None,
        "reverses": None,
        "source": None,
    }


def test_same_names_show_their_nicknames() -> None:
    store = InMemoryKhata()
    seeded(
        store, (BORO_RAHIM, EntryKind.CREDIT, 100, NOON), (CHOTO_RAHIM, EntryKind.CREDIT, 50, NOON)
    )
    names = [line["name"] for line in _get(store).json()["lines"]]
    assert names == ["ছোট রহিম", "বড় রহিম"]


def test_notice_and_last_line_come_from_startup() -> None:
    body = _get(InMemoryKhata(), startup=StartupReport(TORN_NOTICE, "e9")).json()
    assert (body["notice"], body["last_line_id"], body["lines"]) == (TORN_NOTICE, "e9", [])


def test_reads_work_while_the_model_lock_is_held() -> None:
    with ModelLock().hold():
        assert _get(InMemoryKhata()).status_code == 200


def test_damaged_khata_mid_run_is_500_naming_the_line(tmp_path: Path) -> None:
    path = tmp_path / "khata.jsonl"
    store = JsonlKhata(path)
    seeded(store, *[(KARIM, EntryKind.CREDIT, 10 + n, NOON) for n in range(3)])
    first, second, third = path.read_text().splitlines()
    broken = second.replace('"amount":11', '"amount":12')
    path.write_text(f"{first}\n{broken}\n{third}\n")
    refused = _get(JsonlKhata(path))
    assert refused.status_code == 500
    assert (refused.json()["error"], refused.json()["detail"]) == ("khata_damaged", "line 2")


def test_markup_in_names_comes_back_as_plain_json_text() -> None:
    nickname = "<b>রহিম</b>"
    roster = (
        Customer(CustomerId("c02"), Name("রহিম"), (), nickname, None, Category.REGULAR),
        Customer(CustomerId("c03"), Name("রহিম"), (), "ছোট রহিম", None, Category.NEW),
    )
    store = InMemoryKhata()
    seeded(store, (BORO_RAHIM, EntryKind.CREDIT, 100, NOON))
    shop = replace(make_shop(store=store), roster=roster)
    response = client_for(khata_routes(shop, CLEAN), lambda record: None).get("/api/khata")
    assert response.headers["content-type"].startswith("application/json")
    line = response.json()["lines"][0]
    assert line["name"] == nickname
    assert "raw_input" not in line

"""The case's shop: roster conversion, balances seeded as lines, and a clock for replay."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from eval.load import load_shop
from eval.schema import Customer as CaseCustomer
from eval.schema import Seed, SeedEntry

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import Entry
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from bakikhata.interface.ablation.shop_state import (
    ReplayClock,
    SeedPlan,
    seed_khata,
    to_customer,
)

TZ = timezone(timedelta(hours=6))
NOW = datetime(2026, 12, 11, 12, tzinfo=TZ)
SHOP = load_shop(Path("eval/cases/shop.json"))
EXTRA = CaseCustomer("c20", "সুমি", "Sumi", None, None, "01800000000", "new", 350)


def _seeded(tmp_path: Path, seed: Seed | None = None) -> JsonlKhata:
    store = JsonlKhata(tmp_path / "khata.jsonl")
    seed = seed or Seed()
    plan = SeedPlan((*SHOP, *seed.extra_customers), seed, NOW, TZ)
    seed_khata(store, plan, Settings())
    return store


def _outstanding(store: JsonlKhata, customer: str) -> Taka:
    return store.load().khata.outstanding(CustomerId(customer))


def test_to_customer_keeps_nicknames() -> None:
    c02 = next(c for c in SHOP if c.id == "c02")
    customer = to_customer(c02)
    assert customer.name.value == "রহিম"
    assert customer.spellings == ("Rahim", "Boro Rahim")
    assert customer.nickname == "বড় রহিম"
    assert customer.category is Category.REGULAR


def test_opening_balances_become_yesterday_lines(tmp_path: Path) -> None:
    khata = _seeded(tmp_path).load().khata
    assert khata.outstanding(CustomerId("c01")) == Taka(800)
    assert khata.outstanding(CustomerId("c09")) == Taka(-200)
    entries = [line for line in khata.lines if isinstance(line, Entry)]
    assert all(entry.customer != "c07" for entry in entries)
    assert {entry.at for entry in entries} == {NOW - timedelta(days=1)}
    assert khata.entries_today(NOW, TZ) == ()


def test_balance_override_replaces_the_opening(tmp_path: Path) -> None:
    store = _seeded(tmp_path, Seed(balances={"c01": 2000}))
    assert _outstanding(store, "c01") == Taka(2000)


def test_today_entries_are_dated_before_now(tmp_path: Path) -> None:
    seed = Seed(today=(SeedEntry("c04", "payment", 300, 45),))
    khata = _seeded(tmp_path, seed).load().khata
    today = khata.entries_today(NOW, TZ)
    assert [(e.customer, e.at) for e in today] == [("c04", NOW - timedelta(seconds=45))]
    assert khata.outstanding(CustomerId("c04")) == Taka(800)


def test_extra_customer_gets_its_balance(tmp_path: Path) -> None:
    store = _seeded(tmp_path, Seed(extra_customers=(EXTRA,)))
    assert _outstanding(store, "c20") == Taka(350)


def test_seeded_khata_verifies_and_reloads(tmp_path: Path) -> None:
    store = _seeded(tmp_path)
    khata = store.load().khata
    assert khata.verify_chain() is None
    assert JsonlKhata(tmp_path / "khata.jsonl").load().khata.lines == khata.lines


def test_replay_clock() -> None:
    clock = ReplayClock(NOW)
    clock.advance(90.5)
    assert clock.now() == NOW + timedelta(seconds=90.5)
    with pytest.raises(ValueError):
        ReplayClock(datetime(2026, 12, 11, 12))

"""load_roster reads the shop roster JSON into Customers and names what is wrong with it."""

import json
from pathlib import Path

import pytest

from bakikhata.domain.khata.policy import Category
from bakikhata.infrastructure.storage.roster_file import load_roster

_GOOD = {
    "id": "c01", "name_bn": "করিম", "name_latin": "Karim", "nickname_bn": None,
    "nickname_latin": None, "phone": "01712048417", "category": "regular",
    "opening_balance": 800,
}  # fmt: skip


def _write(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "roster.json"
    path.write_text(content, encoding="utf-8")
    return path


def test_shop_roster_loads_twelve_customers() -> None:
    customers = load_roster(Path("eval/cases/shop.json"), 30)
    assert len(customers) == 12
    boro = next(c for c in customers if c.id == "c02")
    assert boro.nickname == "বড় রহিম"
    assert "Boro Rahim" in boro.spellings
    assert sum(c.category is Category.BLOCKED for c in customers) == 1


def test_plain_customer_has_one_spelling_and_no_nickname(tmp_path: Path) -> None:
    (customer,) = load_roster(_write(tmp_path, json.dumps([_GOOD])), 30)
    assert customer.spellings == ("Karim",)
    assert customer.nickname is None


def _without_category() -> str:
    return json.dumps([{k: v for k, v in _GOOD.items() if k != "category"}])


def _with(**changes: object) -> str:
    return json.dumps([{**_GOOD, **changes}])


@pytest.mark.parametrize(
    ("content", "names_id"),
    [
        (None, False),
        ("not json", False),
        (_without_category(), True),
        (_with(category="vip"), True),
        (_with(name_bn="রুবেল2"), True),
        (json.dumps([_GOOD, _GOOD]), True),
        (_with(id=["c01"]), False),
        (_with(id=7), False),
        (_with(id=""), False),
        (_with(name_latin=5), True),
        (_with(name_latin=None), True),
        (_with(nickname_bn=3), True),
        (_with(nickname_latin=["x"]), True),
        (_with(phone=1712048417), True),
    ],
    ids=[
        "missing_file",
        "bad_json",
        "missing_key",
        "unknown_category",
        "bad_name",
        "duplicate_id",
        "id_list",
        "id_int",
        "id_empty",
        "name_latin_int",
        "name_latin_null",
        "nickname_bn_int",
        "nickname_latin_list",
        "phone_int",
    ],
)
def test_bad_rosters_name_the_problem(tmp_path: Path, content: str | None, names_id: bool) -> None:
    path = tmp_path / "roster.json" if content is None else _write(tmp_path, content)
    with pytest.raises(ValueError) as caught:
        load_roster(path, 30)
    assert str(caught.value).startswith(f"roster {path}: ")
    assert ("c01" in str(caught.value)) is names_id

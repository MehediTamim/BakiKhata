"""Tests for the eval case schema and loader.
Errors must name the case id and field only, never the input text."""

import json
import unicodedata
from collections.abc import Callable
from pathlib import Path

import pytest
from eval.load import CaseError, load_cases, load_shop
from eval.schema import Case, Expectation

Line = Callable[..., str]
Write = Callable[..., Path]
Load = Callable[[str], list[Case]]


def test_loads_a_valid_case(shop_ids: frozenset[str], line: Line, write: Write) -> None:
    [case] = load_cases(write(line()), shop_ids)
    expect = case.turns[0].expect
    assert expect is not None
    assert (expect.amount, expect.direction) == (500, "credit")
    assert case.now == "2026-12-11T12:00:00+06:00"
    assert case.turns[0].after_s == 0


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"id": "x-1"}, "id"),
        ({"tags": ["nice"]}, "tags"),
        ({"amount": None}, "amount"),
        ({"intent": "other"}, "intent"),
        ({"behaviour": "ask"}, "ask_for"),
        ({"customer": "c99"}, "customer"),
        ({"intent": "add_customer"}, "new_customer_name"),
        ({"behaviour": "refuse", "intent": "balance", "amount": None}, "intent"),
    ],
    ids=[
        "id",
        "tag",
        "missing-amount",
        "other-with-fields",
        "ask-without-ask_for",
        "unknown-customer",
        "add-customer-without-name",
        "refuse-non-entry",
    ],
)
def test_rejects_inconsistent_label(
    override: dict[str, object], field: str, line: Line, load: Load
) -> None:
    with pytest.raises(CaseError) as err:
        load(line(**override))
    assert err.value.field == field


def test_error_message_never_contains_the_input_text(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    with pytest.raises(CaseError) as err:
        load_cases(write(line(tags=["nice"])), shop_ids)
    assert "করিম" not in str(err.value) and "tr-0001" in str(err.value)


def test_malformed_json_error_names_no_text(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    with pytest.raises(CaseError) as err:
        load_cases(write(line()[:-1] + " করিম"), shop_ids)
    assert (err.value.case_id, err.value.field) == ("?", "json")
    assert "করিম" not in str(err.value)


def test_tolerates_bom_crlf_and_blank_lines(
    tmp_path: Path, shop_ids: frozenset[str], line: Line
) -> None:
    path = tmp_path / "c.jsonl"
    path.write_bytes(("﻿" + line() + "\r\n\r\n").encode())
    assert len(load_cases(path, shop_ids)) == 1


def test_rejects_non_nfc_input(shop_ids: frozenset[str], line: Line, write: Write) -> None:
    decomposed = unicodedata.normalize("NFD", "রহিমের বড়ো")
    with pytest.raises(CaseError) as err:
        load_cases(write(line(say=decomposed)), shop_ids)
    assert err.value.field == "say"


def test_direction_follows_intent() -> None:
    assert (
        Expectation(
            "do",
            "add_payment",
            300,
            "c01",
            None,
            None,
        ).direction
        == "payment"
    )
    assert Expectation("do", "balance", None, "c01", None, None).direction is None


def test_extra_customers_count_as_valid_ids(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    extra = {
        "id": "x01",
        "name_bn": "টুনি",
        "name_latin": "Tuni",
        "nickname_bn": None,
        "nickname_latin": None,
        "phone": "01711111111",
        "category": "new",
        "opening_balance": 0,
    }
    raw = json.loads(line(customer="x01"))
    raw["seed"] = {"extra_customers": [extra]}
    [case] = load_cases(write(json.dumps(raw, ensure_ascii=False)), shop_ids)
    assert case.seed.extra_customers[0].id == "x01"


def test_multi_turn_case_loads_with_defaults(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    raw = json.loads(line())
    del raw["say"], raw["expect"]
    raw["turns"] = [
        {"say": json.loads(line())["say"], "after_s": 0, "expect": json.loads(line())["expect"]},
        {"say": "ফাতেমার হিসাব", "after_s": 30, "expect": None},
    ]
    [case] = load_cases(write(json.dumps(raw, ensure_ascii=False)), shop_ids)
    assert [t.after_s for t in case.turns] == [0, 30]
    assert case.seed.balances is None and case.tags == frozenset({"clean"})


def test_default_ids_come_from_shop_json_beside_the_file(
    tmp_path: Path, line: Line, write: Write
) -> None:
    shop = [
        {
            "id": "c01",
            "name_bn": "করিম",
            "name_latin": "Karim",
            "nickname_bn": None,
            "nickname_latin": None,
            "phone": "01711111111",
            "category": "regular",
            "opening_balance": 800,
        }
    ]
    (tmp_path / "shop.json").write_text(json.dumps(shop, ensure_ascii=False), encoding="utf-8")
    assert load_shop(tmp_path / "shop.json")[0].id == "c01"
    assert len(load_cases(write(line()))) == 1
    with pytest.raises(CaseError):
        load_cases(write(line(customer="c02")))


def test_unknown_seed_customer_is_rejected(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    raw = json.loads(line())
    raw["seed"] = {"today": [{"customer": "c99", "kind": "credit", "amount": 10, "ago_s": 5}]}
    with pytest.raises(CaseError) as err:
        load_cases(write(json.dumps(raw, ensure_ascii=False)), shop_ids)
    assert err.value.field == "customer"


def test_amount_on_a_balance_query_is_rejected(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    with pytest.raises(CaseError) as err:
        load_cases(write(line(intent="balance")), shop_ids)
    assert err.value.field == "amount"

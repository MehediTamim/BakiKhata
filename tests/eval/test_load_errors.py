"""Loader robustness: malformed structure and encoding raise CaseError naming a field only.
The settle-in-full amount rule lives here too."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from eval.load import CaseError, load_cases
from eval.schema import Case

LEAKED = "SECRETTEXT"

Line = Callable[..., str]
Write = Callable[..., Path]
Load = Callable[[str], list[Case]]


def raw_case(line: Line, **patch: object) -> dict[str, object]:
    case: dict[str, object] = json.loads(line())
    case.update(patch)
    return case


def dump(case: dict[str, object]) -> str:
    return json.dumps(case, ensure_ascii=False)


def test_malformed_id_is_never_echoed(shop_ids: frozenset[str], line: Line, write: Write) -> None:
    with pytest.raises(CaseError) as err:
        load_cases(write(line(id=LEAKED)), shop_ids)
    assert (err.value.case_id, err.value.field) == ("?", "id")
    assert LEAKED not in str(err.value)


def _turns_elem(line: Line) -> dict[str, object]:
    case = raw_case(line, turns=[LEAKED])
    del case["say"], case["expect"]
    return case


def _today_elem(line: Line) -> dict[str, object]:
    return raw_case(line, seed={"today": [LEAKED]})


def _extra_elem(line: Line) -> dict[str, object]:
    return raw_case(line, seed={"extra_customers": [LEAKED]})


def _expect_not_object(line: Line) -> dict[str, object]:
    return raw_case(line, expect=LEAKED)


def _seed_not_object(line: Line) -> dict[str, object]:
    return raw_case(line, seed=LEAKED)


@pytest.mark.parametrize(
    ("build", "field"),
    [
        (_turns_elem, "turns"),
        (_today_elem, "today"),
        (_extra_elem, "extra_customers"),
        (_expect_not_object, "expect"),
        (_seed_not_object, "seed"),
    ],
)
def test_non_object_elements_raise_case_error(
    build: Callable[[Line], dict[str, object]], field: str, line: Line, load: Load
) -> None:
    with pytest.raises(CaseError) as err:
        load(dump(build(line)))
    assert err.value.field == field
    assert LEAKED not in str(err.value)


@pytest.mark.parametrize("bad", [True, "5", 1.5, None])
def test_balances_must_be_whole_numbers(
    shop_ids: frozenset[str], bad: object, line: Line, write: Write
) -> None:
    case = raw_case(line, seed={"balances": {"c01": bad}})
    with pytest.raises(CaseError) as err:
        load_cases(write(dump(case)), shop_ids)
    assert err.value.field == "balances"


def test_invalid_utf8_names_the_encoding_only(
    tmp_path: Path, shop_ids: frozenset[str], line: Line
) -> None:
    path = tmp_path / "c.jsonl"
    path.write_bytes(line().encode() + b"\n" + b'{"id": "tr-0002", "say": "\xff\xfe"}\n')
    with pytest.raises(CaseError) as err:
        load_cases(path, shop_ids)
    assert (err.value.case_id, err.value.field) == ("?", "encoding")
    assert "\\xff" not in str(err.value)


def test_settle_full_allows_a_null_amount_payment(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    text = line(intent="add_payment", amount=None, tags=["settle_full"])
    [case] = load_cases(write(text), shop_ids)
    assert case.turns[0].expect is not None and case.turns[0].expect.amount is None


def test_null_amount_payment_without_the_tag_still_fails(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    with pytest.raises(CaseError) as err:
        load_cases(write(line(intent="add_payment", amount=None)), shop_ids)
    assert err.value.field == "amount"


def test_settle_full_does_not_excuse_a_credit_or_a_missing_customer(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    credit = line(amount=None, tags=["settle_full"])
    with pytest.raises(CaseError) as err:
        load_cases(write(credit), shop_ids)
    assert err.value.field == "amount"
    nobody = line(intent="add_payment", amount=None, customer=None, tags=["settle_full"])
    with pytest.raises(CaseError) as err:
        load_cases(write(nobody), shop_ids)
    assert err.value.field == "customer"


def test_handoff_needs_an_undo_or_correct_intent(
    shop_ids: frozenset[str], line: Line, write: Write
) -> None:
    for intent in ("balance", "add_credit", None):
        text = line(behaviour="handoff", intent=intent, amount=None)
        with pytest.raises(CaseError) as err:
            load_cases(write(text), shop_ids)
        assert err.value.field == "intent"


def test_handoff_amount_must_be_null(shop_ids: frozenset[str], line: Line, write: Write) -> None:
    with pytest.raises(CaseError) as err:
        load_cases(write(line(behaviour="handoff", intent="correct_last")), shop_ids)
    assert err.value.field == "amount"
    ok = line(behaviour="handoff", intent="undo_last", amount=None)
    assert len(load_cases(write(ok), shop_ids)) == 1

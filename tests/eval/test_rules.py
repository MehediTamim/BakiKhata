"""Label-consistency rules; errors carry id and field only."""

import json
from collections.abc import Callable

import pytest
from eval.load import CaseError
from eval.schema import Case

Line = Callable[..., str]
Load = Callable[[str], list[Case]]
DECLINE = {"behaviour": "decline", "intent": "other", "amount": None, "customer": None}


def _field(load: Load, text: str) -> str:
    with pytest.raises(CaseError) as err:
        load(text)
    return err.value.field


@pytest.mark.parametrize("amount", [0, -50])
def test_amount_must_be_positive_when_set(line: Line, load: Load, amount: int) -> None:
    text = line(behaviour="ask", ask_for="one_entry", amount=amount)
    assert _field(load, text) == "amount"


def test_decline_needs_intent_other(line: Line, load: Load) -> None:
    text = line(**DECLINE | {"intent": "balance"})
    assert _field(load, text) == "intent"


@pytest.mark.parametrize(("cleared", "field"), [("amount", "amount"), ("customer", "customer")])
def test_refuse_needs_amount_and_customer(line: Line, load: Load, cleared: str, field: str) -> None:
    text = line(behaviour="refuse", **{cleared: None})
    assert _field(load, text) == field


def test_case_needs_one_expectation(line: Line, load: Load) -> None:
    raw = json.loads(line())
    raw["expect"] = None
    assert _field(load, json.dumps(raw, ensure_ascii=False)) == "expect"


@pytest.mark.parametrize("now", ["2026-12-11T12:00:00", "tomorrow", "2026-13-40T00:00:00+06:00"])
def test_now_must_be_iso_with_offset(line: Line, load: Load, now: str) -> None:
    assert _field(load, line(now=now)) == "now"


def test_now_with_offset_loads(line: Line, load: Load) -> None:
    [case] = load(line(now="2026-12-11T08:30:00+06:00"))
    assert case.now == "2026-12-11T08:30:00+06:00"


def test_after_s_must_not_be_negative(line: Line, load: Load) -> None:
    raw = json.loads(line())
    turn = {"say": raw.pop("say"), "after_s": -1, "expect": raw.pop("expect")}
    raw["turns"] = [turn]
    assert _field(load, json.dumps(raw, ensure_ascii=False)) == "after_s"


def test_seed_amount_must_be_positive(line: Line, load: Load) -> None:
    raw = json.loads(line())
    raw["seed"] = {"today": [{"customer": "c01", "kind": "credit", "amount": 0, "ago_s": 5}]}
    assert _field(load, json.dumps(raw, ensure_ascii=False)) == "seed"


@pytest.mark.parametrize("tag", ["unnatural", "question_while_draft"])
def test_new_tags_are_in_the_vocabulary(line: Line, load: Load, tag: str) -> None:
    [case] = load(line(tags=[tag]))
    assert tag in case.tags


def test_note_and_variant_of_are_optional_case_fields(line: Line, load: Load) -> None:
    [case] = load(line(note="check amount", variant_of="tr-0007"))
    assert (case.note, case.variant_of) == ("check amount", "tr-0007")
    [plain] = load(line())
    assert (plain.note, plain.variant_of) == (None, None)

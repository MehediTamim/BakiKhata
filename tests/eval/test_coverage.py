"""Coverage counts: intent by language and tag totals on synthetic cases."""

import json
from collections.abc import Callable

import pytest
from eval.coverage import intent_language_counts, render, tag_counts
from eval.schema import Case

from eval import coverage


def test_coverage_counts_intent_by_language(
    load: Callable[[str], list[Case]], line: Callable[..., str]
) -> None:
    cases = [
        load(line(id="tr-0001", language="bangla"))[0],
        load(line(id="tr-0002", language="bangla"))[0],
        load(line(id="tr-0003", language="english", tags=["clean", "typo"]))[0],
    ]
    table = intent_language_counts(cases)
    assert table["add_credit"]["bangla"] == 2
    assert table["add_credit"]["english"] == 1
    assert tag_counts(cases)["clean"] == 3
    assert tag_counts(cases)["typo"] == 1
    text = render({"train": cases})
    assert "| train | 3 |" in text
    assert "| add_credit | 2 | 0 | 1 | 0 | 3 |" in text


def test_null_intent_multi_turn_and_zero_tags(
    load: Callable[[str], list[Case]], line: Callable[..., str]
) -> None:
    null_case = load(
        line(
            id="tr-0004", intent=None, behaviour="ask", amount=None, customer=None, ask_for="intent"
        )
    )[0]
    expect = json.loads(line())["expect"]
    turns = [
        {"say": "হ্যাঁ", "after_s": 0, "expect": None},
        {"say": "করিম ৫০০ বাকি", "after_s": 5, "expect": expect},
    ]
    base = {"id": "fu-0001", "language": "banglish", "tags": ["clean"], "group_id": "g"}
    multi = load(
        json.dumps(
            {**base, "source": "blind", "verified_by": None, "turns": turns}, ensure_ascii=False
        )
    )[0]
    table = intent_language_counts([null_case, multi])
    assert table["null"]["bangla"] == 1 and table["add_credit"]["banglish"] == 1
    text = render({"f": [null_case, multi]})
    assert "| clean | 2 |" in text and "| typo |" not in text


def test_a_language_without_a_column_is_an_explicit_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(coverage, "LANG_ORDER", ("bangla", "banglish", "english"))
    with pytest.raises(ValueError, match="LANG_ORDER"):
        coverage.render({})

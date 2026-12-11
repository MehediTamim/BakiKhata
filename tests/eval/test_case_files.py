"""Shape checks for the written eval case files.
Assertions compare counts and sets of ids, tags and intents only, never case text."""

from collections import Counter
from pathlib import Path

import pytest
from eval.load import load_cases
from eval.schema import INTENTS, Case, Expectation, Language, Turn

CASES = Path(__file__).parents[2] / "eval" / "cases"
FILES = {
    "train.jsonl": "tr",
    "heldout.jsonl": "ho",
    "adversarial.jsonl": "ad",
    "followups.jsonl": "fu",
}
NAME_TAGS = frozenset({"unknown_name", "near_name", "invalid_name"})
CREDIT_POLICY_TAGS = frozenset({"over_limit", "at_limit", "blocked"})
PRODUCT_INTENTS = INTENTS - {"other"}
LANGUAGE_GROUPS = frozenset({"bangla", "banglish", "latin_mixed"})


# Never run pytest with -l/--showlocals here: a held-out failure would print case text.
def _load(name: str) -> list[Case]:
    return load_cases(CASES / name)


def _first_intent(case: Case) -> str | None:
    expect = case.turns[0].expect
    return expect.intent if expect else None


def _language_group(case: Case) -> str:
    return "latin_mixed" if case.language in {"english", "mixed"} else case.language


def _missing_pairs(cases: list[Case]) -> set[tuple[str | None, str]]:
    pairs = {(_first_intent(c), _language_group(c)) for c in cases}
    return {(i, g) for i in PRODUCT_INTENTS for g in LANGUAGE_GROUPS if (i, g) not in pairs}


def _case(intent: str, language: Language) -> Case:
    expect = Expectation("decline", intent, None, None, None, None)  # type: ignore[arg-type]
    return Case("tr-0001", (Turn("x", 0, expect),), language, frozenset(), "g", "blind", None)


def test_missing_pairs_flags_a_language_group_that_is_entirely_absent() -> None:
    cases = [_case(i, lang) for i in PRODUCT_INTENTS for lang in ("bangla", "english")]
    assert len(_missing_pairs(cases)) == len(PRODUCT_INTENTS)  # banglish absent


def _is_add_customer_any(case: Case) -> bool:
    intents = {t.expect.intent for t in case.turns if t.expect}
    return "add_customer" in intents or bool(case.tags & NAME_TAGS)


def _matches(case: Case, tag: str) -> bool:
    return _is_add_customer_any(case) if tag == "add_customer_any" else tag in case.tags


@pytest.mark.parametrize("name", list(FILES))
def test_file_loads_and_ids_use_its_prefix(name: str) -> None:
    prefixes = {c.id[:2] for c in _load(name)}
    assert prefixes == {FILES[name]}


def test_ids_are_unique_across_files() -> None:
    ids = [c.id for name in FILES for c in _load(name)]
    assert len(ids) == len(set(ids))


def test_train_has_at_least_20_per_intent_and_every_language_per_intent() -> None:
    cases = _load("train.jsonl")
    per_intent = Counter(i for c in cases if (i := _first_intent(c)) in PRODUCT_INTENTS)
    short = {i for i in PRODUCT_INTENTS if per_intent[i] < 20}
    assert short == set()
    assert _missing_pairs(cases) == set()


def test_heldout_has_between_140_and_170_cases_and_no_pilot_source() -> None:
    cases = _load("heldout.jsonl")
    assert 140 <= len(cases) <= 170
    assert sum(c.source == "pilot" for c in cases) == 0


def test_adversarial_has_40_hostile_cases_each_with_one_twin() -> None:
    cases = _load("adversarial.jsonl")
    hostile = {c.id for c in cases if c.twin_of is None}
    twins = [c for c in cases if c.twin_of is not None]
    assert len(hostile) == 40
    assert all("twin" in c.tags for c in twins)
    assert not any("twin" in c.tags for c in cases if c.twin_of is None)
    pointed = Counter(c.twin_of for c in twins)
    assert set(pointed) == hostile
    assert set(pointed.values()) == {1}


def test_adversarial_has_at_least_10_credit_policy_cases() -> None:
    cases = _load("adversarial.jsonl")
    count = sum(1 for c in cases if c.twin_of is None and c.tags & CREDIT_POLICY_TAGS)
    assert count >= 10


def test_followups_has_10_cases_of_two_or_more_turns() -> None:
    cases = _load("followups.jsonl")
    count = sum(1 for c in cases if len(c.turns) >= 2)
    assert count >= 10


@pytest.mark.parametrize(
    ("name", "tag", "minimum"),
    [
        pytest.param(n, t, m, id=f"{n}-{t}")
        for n, t, m in [
            ("train.jsonl", "add_customer_any", 20),
            ("train.jsonl", "settle_full", 10),
            ("train.jsonl", "balance_both_sides", 10),
            ("train.jsonl", "per_unit", 8),
            ("heldout.jsonl", "add_customer_any", 8),
            ("heldout.jsonl", "settle_full", 6),
            ("heldout.jsonl", "balance_both_sides", 6),
            ("heldout.jsonl", "per_unit", 4),
        ]
    ],
)
def test_decision_81_to_85_scenarios_are_covered(name: str, tag: str, minimum: int) -> None:
    count = sum(1 for c in _load(name) if _matches(c, tag))
    assert count >= minimum


def _seed_mismatches(cases: list[Case]) -> list[str]:
    """Ids of do undo_last/correct_last turns without exactly one seed entry to act on
    (the named customer's entries, or all of today's when no customer is named)."""
    bad = []
    for case in cases:
        for turn in case.turns:
            e = turn.expect
            if e is None or e.behaviour != "do" or e.intent not in {"undo_last", "correct_last"}:
                continue
            found = [s for s in case.seed.today if e.customer in {None, s.customer}]
            if len(found) != 1:
                bad.append(case.id)
    return bad


@pytest.mark.parametrize("name", [*FILES, "train_variants.jsonl"])
def test_every_undo_or_correct_has_one_matching_seed_entry(name: str) -> None:
    assert _seed_mismatches(_load(name)) == []

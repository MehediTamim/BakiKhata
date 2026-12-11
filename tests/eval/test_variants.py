"""Tests for the train-only variant generator."""

import dataclasses
import json
import random
from pathlib import Path

import pytest
from eval.load import load_cases, load_shop
from eval.make_variants import SWAPS, build, main, name_tokens, variants
from eval.schema import Case, Expectation, Turn

EXPECT = Expectation("do", "add_credit", 500, "c01", None, None)


def _case(say: str, case_id: str = "tr-0001") -> Case:
    return Case(
        case_id, (Turn(say, 0, EXPECT),), "banglish", frozenset({"clean"}), "g1", "blind", "x"
    )


def _rng(seed: int = 13) -> random.Random:
    return random.Random(seed)  # noqa: S311 - seeded on purpose


def _says(made: list[Case]) -> list[str]:
    return [c.turns[0].say for c in made]


def test_digit_variant_keeps_labels() -> None:
    made = variants(_case("karim 500 taka"), _rng())
    digit = next(c for c in made if "৫০০" in c.turns[0].say)
    assert digit.turns[0].say == "karim ৫০০ taka"
    assert digit.turns[0].expect == EXPECT
    assert digit.group_id == "g1"


def test_no_variant_when_text_unchanged() -> None:
    assert variants(_case("করিম"), _rng()) == []


def test_typo_never_touches_names_or_numbers() -> None:
    names = frozenset({"karim"})
    for seed in range(50):
        for c in variants(_case("karim 500 baki"), _rng(seed), names):
            say = c.turns[0].say
            assert "karim" in say
            assert "500" in say or "৫০০" in say
    typo = [
        c for s in range(50) for c in variants(_case("karim kalke"), _rng(s), names)
        if "typo" in c.tags
    ]  # fmt: skip
    assert typo and all(c.turns[0].say.startswith("karim ") for c in typo)
    assert not [c for c in variants(_case("karim 500"), _rng(1), names) if "typo" in c.tags]


def test_variant_ids_and_source() -> None:
    made = variants(_case("karim 500 taka baki"), _rng())
    assert made
    assert all(c.id.startswith("tv-") and c.source == "variant" for c in made)
    assert all(c.verified_by is None and c.group_id == "g1" for c in made)
    assert [c for c in made if "typo" in c.tags]


FORBIDDEN = {
    "dilam", "dise", "nilam", "nise", "dilo", "nilo", "baki", "dhar", "joma", "shodh", "pay",
    "paid", "dey", "dew", "pai", "nai", "na", "noy", "nei", "not", "never", "no",
}  # fmt: skip


def test_spelling_table_has_no_direction_payment_or_negation_words() -> None:
    assert len(SWAPS) == 12
    assert FORBIDDEN.isdisjoint({w for pair in SWAPS for w in pair})


def test_spelling_swap_applies() -> None:
    assert "karim 500 taka" in _says(variants(_case("karim 500 tk"), _rng()))


def _tagged(say: str, *tags: str) -> Case:
    return dataclasses.replace(_case(say), tags=frozenset(tags))


def test_swap_to_bangla_adds_bangla_digits_tag() -> None:
    made = variants(_tagged("karim 500 taka", "clean"), _rng())
    digit = next(c for c in made if "৫০০" in c.turns[0].say)
    assert digit.tags == {"clean", "bangla_digits"}


def test_swap_to_ascii_drops_bangla_digits_tag() -> None:
    made = variants(_tagged("করিম ৫০০ টাকা", "clean", "bangla_digits"), _rng())
    digit = next(c for c in made if "500" in c.turns[0].say)
    assert digit.tags == {"clean"}


def test_tag_kept_when_bangla_digits_remain() -> None:
    made = variants(_tagged("karim ৫০০ tk", "bangla_digits"), _rng())
    spelling = next(c for c in made if "taka" in c.turns[0].say)
    assert "bangla_digits" in spelling.tags


def test_build_refuses_heldout_path(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="train"):
        build(tmp_path / "heldout.jsonl", tmp_path / "out.jsonl")


def test_refuses_to_build_from_non_train_file(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="train"):
        main([str(tmp_path / "heldout.jsonl")])


def test_bangla_text_survives_unchanged_outside_digits() -> None:
    say = "করিম ভাই ৫০০ টাকার বাকি নিল"
    made = variants(_case(say), _rng())
    assert _says(made) == ["করিম ভাই 500 টাকার বাকি নিল"]


def test_name_tokens_cover_nicknames() -> None:
    shop = load_shop(Path(__file__).resolve().parents[2] / "eval" / "cases" / "shop.json")
    tokens = name_tokens(shop)
    assert {"karim", "boro", "choto", "rahim"} <= tokens


def _train_dir(tmp_path: Path) -> Path:
    shop = Path(__file__).resolve().parents[2] / "eval" / "cases" / "shop.json"
    (tmp_path / "shop.json").write_text(shop.read_text(encoding="utf-8"), encoding="utf-8")
    row = {"id": "tr-0001", "say": "karim 500 taka baki nise", "language": "banglish",
           "tags": ["clean"], "group_id": "g", "source": "blind", "verified_by": None,
           "expect": dataclasses.asdict(EXPECT)}  # fmt: skip
    (tmp_path / "train.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    return tmp_path


def test_two_runs_are_identical_and_loadable(tmp_path: Path) -> None:
    folder = _train_dir(tmp_path)
    out = folder / "train_variants.jsonl"
    first = build(folder / "train.jsonl", out)
    one = out.read_bytes()
    out.write_text("stale\n", encoding="utf-8")
    assert build(folder / "train.jsonl", out) == first
    assert out.read_bytes() == one
    cases = load_cases(out)
    assert [c.id for c in cases] == [f"tv-{n:04d}" for n in range(1, first + 1)]


def test_variants_carry_variant_of_the_source_id() -> None:
    made = variants(_case("karim 500 taka baki", case_id="tr-0042"), _rng())
    assert made and {c.variant_of for c in made} == {"tr-0042"}


@pytest.mark.parametrize("word", ["hajar", "thousand", "baki", "dilam", "joma", "paid", "shodh"])
def test_typo_skips_number_and_direction_words(word: str) -> None:
    case, names = _case(f"karim {word}"), frozenset({"karim"})
    typos = [c for s in range(30) for c in variants(case, _rng(s), names) if "typo" in c.tags]
    assert typos == []


def test_built_variants_point_at_their_train_case(tmp_path: Path) -> None:
    folder = _train_dir(tmp_path)
    build(folder / "train.jsonl", folder / "train_variants.jsonl")
    assert {c.variant_of for c in load_cases(folder / "train_variants.jsonl")} == {"tr-0001"}

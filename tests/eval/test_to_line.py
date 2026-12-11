"""The one case serialiser (load.to_line): what it writes parses back to the same case."""

import json

from eval.load import parse_line, to_line
from eval.schema import Case, Customer, Expectation, Seed, SeedEntry, Turn

EXPECT = Expectation("do", "add_credit", 500, "c01", None, None)
EXTRA = Customer("x01", "টুনি", "Tuni", None, None, "01711111111", "new", 0)


def _case(**changes: object) -> Case:
    base = Case("tr-0001", (Turn("করিম ৫০০", 0, EXPECT),), "bangla", frozenset({"clean"}),
                "g1", "blind", None)  # fmt: skip
    return Case(**{**{f: getattr(base, f) for f in Case.__slots__}, **changes})


def test_single_turn_uses_the_shorthand_and_omits_defaults() -> None:
    raw = json.loads(to_line(_case()))
    assert raw["say"] == "করিম ৫০০" and raw["expect"]["amount"] == 500
    assert not {"turns", "seed", "now", "twin_of", "variant_of", "note"} & set(raw)


def test_full_case_round_trips() -> None:
    seed = Seed({"c01": 900}, (SeedEntry("c01", "credit", 300, 600),), (EXTRA,))
    turns = (Turn("করিম ৫০০", 0, EXPECT), Turn("হ্যাঁ", 20, None))
    case = _case(turns=turns, seed=seed, twin_of="ad-0001", now="2026-12-11T09:00:00+06:00",
                 variant_of="tr-0002", note="owner note")  # fmt: skip
    assert parse_line(to_line(case)) == case


def test_text_is_written_as_utf8_not_escapes() -> None:
    assert "\\u" not in to_line(_case())

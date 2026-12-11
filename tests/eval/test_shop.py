"""Tests for the fixed demo shop and the labelling guide's JSON examples.
The examples are loaded for real so the guide cannot drift from the loader."""

import json
import re
from pathlib import Path

from eval.load import load_cases, load_shop

EVAL = Path(__file__).resolve().parents[2] / "eval"
SHOP = EVAL / "cases" / "shop.json"


def test_shop_has_twelve_customers_with_unique_ids() -> None:
    shop = load_shop(SHOP)
    assert [c.id for c in shop] == [f"c{n:02d}" for n in range(1, 13)]


def test_two_rahims_differ_by_nickname_and_phone_suffix() -> None:
    by_id = {c.id: c for c in load_shop(SHOP)}
    a, b = by_id["c02"], by_id["c03"]
    assert a.name_bn == b.name_bn == "রহিম"
    assert a.nickname_bn != b.nickname_bn
    assert a.phone[-3:] != b.phone[-3:]


def test_every_category_is_present() -> None:
    assert {c.category for c in load_shop(SHOP)} == {"regular", "new", "blocked"}


def test_phones_are_eleven_digits_starting_01() -> None:
    phones = [c.phone for c in load_shop(SHOP)]
    assert all(re.fullmatch(r"01\d{9}", p) for p in phones)
    assert len({p[-3:] for p in phones}) == len(phones)


def test_labelling_examples_load(tmp_path: Path) -> None:
    text = (EVAL / "labelling.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```json\n(.*?)```", text, flags=re.DOTALL)
    assert len(blocks) == 2
    lines = [json.dumps(json.loads(b), ensure_ascii=False) for b in blocks]
    path = tmp_path / "shop.json"
    path.write_text(SHOP.read_text(encoding="utf-8"), encoding="utf-8")
    cases_file = tmp_path / "examples.jsonl"
    cases_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    single, multi = load_cases(cases_file)
    assert len(single.turns) == 1 and len(multi.turns) > 1


PLAN_TABLE = {
    "c01": (None, "regular", 800),
    "c02": ("বড় রহিম", "regular", 1500),
    "c03": ("ছোট রহিম", "new", 300),
    "c04": (None, "regular", 1100),
    "c05": (None, "new", 600),
    "c06": (None, "regular", 2000),
    "c07": ("জবা", "regular", 0),
    "c08": (None, "regular", 4200),
    "c09": ("মিনু", "regular", -200),
    "c10": (None, "new", 950),
    "c11": ("শফি", "regular", 3000),
    "c12": (None, "blocked", 700),
}
# A hit means a brief names a verb or a model detail.
LEAK_WORDS = re.compile(r"regex|lexicon|নিল|দিল|baki|dilo|nilo|জমা|শোধ")
JSON_BLOCK = re.compile(r"```json\n.*?```", re.DOTALL)


def test_opening_balance_nickname_and_category_match_the_plan() -> None:
    actual = {c.id: (c.nickname_bn, c.category, c.opening_balance) for c in load_shop(SHOP)}
    assert actual == PLAN_TABLE


def test_blind_writer_customer_table_matches_shop_json() -> None:
    text = (EVAL / "briefs" / "blind-writer.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (c\d\d) \| (\S+) \| (\S+) \|.*\| (\d{3}) \|$", text, re.MULTILINE)
    expected = [(c.id, c.name_bn, c.name_latin, c.phone[-3:]) for c in load_shop(SHOP)]
    assert rows == expected


def test_guides_never_name_verbs_or_model_internals() -> None:
    files = [EVAL / "labelling.md", *sorted((EVAL / "briefs").glob("*.md"))]
    assert len(files) == 3
    for path in files:
        prose = JSON_BLOCK.sub("", path.read_text(encoding="utf-8"))
        assert LEAK_WORDS.search(prose) is None, path.name

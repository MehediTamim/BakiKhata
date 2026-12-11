"""Leakage I8: a second score with shop names masked, and held-out near-duplicate pairs.
Synthetic cases only; the report must carry ids and scores, never text."""

import json
from pathlib import Path

import pytest
from eval.load import load_shop

from eval import leakage

SHOP = [
    {"id": "c01", "name_bn": "করিম", "name_latin": "Karim", "nickname_bn": None,
     "nickname_latin": None, "phone": "01700000001", "category": "regular", "opening_balance": 0},
    {"id": "c02", "name_bn": "রহিম", "name_latin": "Rahim", "nickname_bn": "বড় রহিম",
     "nickname_latin": "Boro Rahim", "phone": "01700000002", "category": "regular",
     "opening_balance": 0},
]  # fmt: skip
TRAIN = "karim 500 taka baki likho"
SWAPPED = "boro rahim 500 taka baki likho"


def _row(case_id: str, say: str) -> str:
    expect = {"behaviour": "decline", "intent": "other", "amount": None, "customer": None,
              "ask_for": None, "new_customer_name": None}  # fmt: skip
    case = {"id": case_id, "say": say, "language": "banglish", "tags": ["clean"], "group_id": "g",
            "source": "blind", "verified_by": None, "expect": expect}  # fmt: skip
    return json.dumps(case)


def _dir(tmp_path: Path, held: list[str]) -> Path:
    (tmp_path / "shop.json").write_text(json.dumps(SHOP, ensure_ascii=False), encoding="utf-8")
    files = {"train": [_row("tr-0001", TRAIN)], "heldout": held, "adversarial": []}
    for name, lines in files.items():
        (tmp_path / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path


def _masked_score(tmp_path: Path, a: str, b: str) -> float:
    pattern = leakage.name_pattern(load_shop(_dir(tmp_path, []) / "shop.json"))
    vec = leakage.char_ngrams
    return leakage.cosine(vec(leakage.masked(a, pattern)), vec(leakage.masked(b, pattern)))


def test_masking_makes_a_name_swap_score_as_a_copy(tmp_path: Path) -> None:
    plain = leakage.cosine(leakage.char_ngrams(TRAIN), leakage.char_ngrams(SWAPPED))
    assert plain < leakage.THRESHOLD <= _masked_score(tmp_path, TRAIN, SWAPPED)
    assert _masked_score(tmp_path, "করিমের ৫০০ টাকা", "বড় রহিমের 500 টাকা") >= leakage.THRESHOLD


def test_masking_leaves_other_words_alone(tmp_path: Path) -> None:
    pattern = leakage.name_pattern(load_shop(_dir(tmp_path, []) / "shop.json"))
    assert leakage.masked("Karimganj bazar rahim", pattern) == "<c>ganj bazar <c>"
    assert leakage.masked("abrahim", pattern) == "abrahim"


def test_run_reports_masked_flags_and_heldout_pairs_by_id(tmp_path: Path) -> None:
    held = [_row("ho-0001", SWAPPED), _row("ho-0002", "fatema 200 taka joma"),
            _row("ho-0003", "fatema 200 taka joma")]  # fmt: skip
    report = tmp_path / "leakage.md"
    found = leakage.run(_dir(tmp_path, held), report)
    assert (found.flagged, found.total, found.masked, found.heldout_pairs) == (0, 3, 1, 1)
    text = report.read_text(encoding="utf-8")
    masked = text.split("## Flagged with names masked")[1].split("## Held-out near-duplicates")[0]
    pairs = text.split("## Held-out near-duplicates")[1].split("## All cases")[0]
    assert "ho-0001" in masked and "ho-0002" not in masked
    assert "| ho-0002 | ho-0003 |" in pairs
    assert "fatema" not in text and "rahim" not in text


def test_main_prints_one_line_per_score(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(leakage, "CASES", _dir(tmp_path, [_row("ho-0001", SWAPPED)]))
    monkeypatch.setattr(leakage, "REPORT", tmp_path / "r.md")
    leakage.main()
    assert capsys.readouterr().out.splitlines() == [
        "flagged: 0 of 1 (review band: 0)",
        "names masked: flagged 1 of 1",
        "heldout near-duplicate pairs: 0",
    ]

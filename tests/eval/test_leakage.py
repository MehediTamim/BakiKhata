"""Tests for the leakage audit using synthetic cases only."""

import json
import unicodedata
from pathlib import Path

from eval.leakage import audit, canonical, char_ngrams, cosine, render, run
from eval.load import load_cases

SECRET = "zxqvw secret phrase"  # noqa: S105


def _row(case_id: str, say: str) -> str:
    return json.dumps(
        {
            "id": case_id,
            "say": say,
            "language": "english",
            "tags": ["clean"],
            "group_id": "g",
            "source": "blind",
            "verified_by": None,
            "expect": {
                "behaviour": "decline",
                "intent": "other",
                "amount": None,
                "customer": None,
                "ask_for": None,
                "new_customer_name": None,
            },
        }
    )


def test_identical_texts_score_one() -> None:
    a = char_ngrams("karim 500 taka baki")
    assert abs(cosine(a, char_ngrams("karim 500 taka baki")) - 1.0) < 1e-9


def test_unrelated_texts_score_below_point_three() -> None:
    assert cosine(char_ngrams("karim 500 taka baki"), char_ngrams("zzz qqq www")) < 0.3


def _dir(tmp_path: Path, train: list[str], held: list[str], adv: list[str]) -> Path:
    (tmp_path / "shop.json").write_text(
        json.dumps([{"id": "c01", "name_bn": "ক", "name_latin": "K", "nickname_bn": None,
                     "nickname_latin": None, "phone": "01700000000", "category": "regular",
                     "opening_balance": 0}]),
        encoding="utf-8",
    )  # fmt: skip
    for name, lines in (("train", train), ("heldout", held), ("adversarial", adv)):
        (tmp_path / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path


def test_report_lists_ids_not_text(tmp_path: Path) -> None:
    folder = _dir(
        tmp_path,
        [_row("tr-0001", "hello there good morning shop")],
        [_row("ho-0001", SECRET), _row("ho-0002", "hello there good morning shop")],
        [_row("ad-0001", "hello there good morning shop")],
    )
    report = tmp_path / "leakage.md"
    assert run(folder, report)[:3] == (2, 3, 0)
    text = report.read_text(encoding="utf-8")
    assert "ho-0002" in text and "tr-0001" in text
    assert SECRET not in text and "hello" not in text


def test_train_variants_join_the_train_side(tmp_path: Path) -> None:
    folder = _dir(tmp_path, [_row("tr-0001", "aaa bbb")], [_row("ho-0001", SECRET)], [])
    (folder / "train_variants.jsonl").write_text(_row("tv-0001", SECRET) + "\n", encoding="utf-8")
    assert run(folder, tmp_path / "r.md")[:3] == (1, 1, 0)


def test_audit_returns_nearest_id_and_render_flags(tmp_path: Path) -> None:
    say = "alpha beta gamma delta"
    folder = _dir(tmp_path, [_row("tr-0001", say)], [_row("ho-0001", say)], [])
    ids = frozenset({"c01"})
    rows = audit(load_cases(folder / "train.jsonl", ids), load_cases(folder / "heldout.jsonl", ids))
    assert rows[0][:2] == ("ho-0001", "tr-0001")
    assert "ho-0001" in render(rows).split("## Flagged")[1].split("## Review")[0]


def _score(a: str, b: str) -> float:
    return cosine(char_ngrams(canonical(a)), char_ngrams(canonical(b)))


def test_bangla_digit_copy_flags() -> None:
    assert _score("karim ৫০০ taka", "karim 500 taka") >= 0.95


def test_spelling_swap_copy_flags() -> None:
    assert _score("karim 500 tk baki nise", "karim 500 taka baki nise") >= 0.95


def test_nfd_copy_flags() -> None:
    nfc = "ছোট রহিম ৫০০ টাকা"
    assert _score(unicodedata.normalize("NFD", nfc), nfc) >= 0.95


def test_canonical_normalises_nfc() -> None:
    assert canonical(unicodedata.normalize("NFD", "কেন")) == "কেন"


def test_canonical_keeps_names() -> None:
    assert canonical("Karim") == "karim"


def test_unrelated_canonical_texts_stay_low() -> None:
    assert _score("karim 500 taka baki", "zzz qqq www") < 0.3


def test_review_band_is_listed_by_id_and_score_only() -> None:
    rows = [("ho-0001", "tr-0001", 0.90), ("ho-0002", "tr-0002", 0.97), ("ho-0003", "tr-0003", 0.2)]
    text = render(rows)
    band = text.split("## Review band")[1].split("## All cases")[0]
    assert "ho-0001" in band and "ho-0002" not in band and "ho-0003" not in band


def test_run_counts_review_band(tmp_path: Path) -> None:
    near = (
        "alpha beta gamma delta epsilon zeta eta theta",
        "alpha beta gamma delta epsilon zeta omega theta",
    )
    assert 0.85 <= _score(*near) < 0.95
    folder = _dir(tmp_path, [_row("tr-0001", near[0])], [_row("ho-0001", near[1])], [])
    assert run(folder, tmp_path / "r.md")[:3] == (0, 1, 1)

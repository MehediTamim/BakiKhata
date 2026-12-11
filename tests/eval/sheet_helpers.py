"""Shared fixtures and helpers for the label sheet tests (synthetic cases in tmp_path)."""

import csv
import json
from collections.abc import Callable
from pathlib import Path

from eval import label_sheet

SAY2 = "ফাতেমা ২০০ টাকা বাকি লেখো"
SHOP = [
    {"id": f"c{n:02d}", "name_bn": "ক", "name_latin": "k", "nickname_bn": None,
     "nickname_latin": None, "phone": "01700000000", "category": "regular", "opening_balance": 0}
    for n in range(1, 13)
]  # fmt: skip
SHOP[1] |= {"name_bn": "রহিম", "nickname_bn": "বড় রহিম"}
SHOP[3] |= {"name_bn": "ফাতেমা", "opening_balance": 1100}
EXPECT = {
    "behaviour": "do",
    "intent": "add_credit",
    "amount": 200,
    "customer": "c04",
    "ask_for": None,
    "new_customer_name": None,
}


def _multi(case_id: str = "fu-0001") -> str:
    turns = [
        {"say": SAY2, "after_s": 0, "expect": EXPECT},
        {"say": "হ্যাঁ", "after_s": 20, "expect": None},
    ]
    case = {"id": case_id, "turns": turns, "language": "bangla", "tags": ["clean"],
            "group_id": "g2", "source": "blind", "verified_by": None}  # fmt: skip
    return json.dumps(case, ensure_ascii=False)


def make_cases_file(tmp_path: Path, line: Callable[..., str]) -> Path:
    (tmp_path / "shop.json").write_text(json.dumps(SHOP), encoding="utf-8")
    path = tmp_path / "heldout.jsonl"
    body = "\n".join([line(id="ho-0001"), line(id="ho-0002", amount=700), _multi()])
    path.write_bytes((body + "\n").encode("utf-8"))
    return path


def _read(sheet: Path) -> list[dict[str, str]]:
    with sheet.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _write(sheet: Path, rows: list[dict[str, str]]) -> None:
    with sheet.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=label_sheet.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _export(path: Path, tmp_path: Path) -> Path:
    return label_sheet.export(path, tmp_path / "review", force=True)[0]


def _cases(path: Path) -> list[dict[str, object]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]

"""Shared eval-test helpers, exposed as fixtures so test modules never import each other."""

import dataclasses
import json
from collections.abc import Callable
from pathlib import Path

import pytest
from eval.label_sheet import VERIFIER
from eval.load import load_cases
from eval.schema import Case, Expectation

SAY = "করিম ৫০০ টাকা বাকি নিল"


def _line(**overrides: object) -> str:
    """One valid single-turn JSON line; overrides patch top-level or expect keys."""
    expect: dict[str, object] = {
        "behaviour": "do",
        "intent": "add_credit",
        "amount": 500,
        "customer": "c01",
        "ask_for": None,
        "new_customer_name": None,
    }
    case: dict[str, object] = {
        "id": "tr-0001",
        "say": SAY,
        "language": "bangla",
        "tags": ["clean"],
        "group_id": "g1",
        "source": "blind",
        "verified_by": None,
    }
    for key, value in overrides.items():
        (expect if key in expect else case)[key] = value
    case["expect"] = expect
    return json.dumps(case, ensure_ascii=False)


def _write(directory: Path, *lines: str) -> Path:
    path = directory / "c.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def line() -> Callable[..., str]:
    return _line


@pytest.fixture
def write(tmp_path: Path) -> Callable[..., Path]:
    """Write JSON lines to tmp_path/c.jsonl and return the path."""
    return lambda *lines: _write(tmp_path, *lines)


@pytest.fixture
def shop_ids() -> frozenset[str]:
    return frozenset(f"c{n:02d}" for n in range(1, 13))


@pytest.fixture
def load(write: Callable[..., Path], shop_ids: frozenset[str]) -> Callable[[str], list[Case]]:
    """Write one JSON line to a temp file and load it against the demo shop ids."""
    return lambda text: load_cases(write(text), shop_ids)


@pytest.fixture
def report_root(tmp_path: Path) -> Path:
    """A repo root with verified synthetic gated splits and a perfect cascade run on held-out."""
    cases = tmp_path / "eval" / "cases"
    cases.mkdir(parents=True)
    real_shop = Path(__file__).resolve().parents[2] / "eval" / "cases" / "shop.json"
    (cases / "shop.json").write_text(real_shop.read_text(encoding="utf-8"), encoding="utf-8")
    for name, prefix in (("heldout", "ho"), ("adversarial", "ad"), ("followups", "fu")):
        lines = [_line(id=f"{prefix}-000{n}", verified_by=VERIFIER) for n in range(1, 4)]
        (cases / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    run = tmp_path / "runs" / "cascade"
    run.mkdir(parents=True)
    (run / "run.json").write_text(json.dumps({"splits": ["heldout"]}), encoding="utf-8")
    records = [
        _trace("heldout", c.id, c.turns[0].expect) for c in load_cases(cases / "heldout.jsonl")
    ]
    (run / "traces.jsonl").write_text("\n".join(records) + "\n", encoding="utf-8")
    return tmp_path


def _trace(split: str, case_id: str, expect: Expectation | None) -> str:
    assert expect is not None
    fields: dict[str, object] = dataclasses.asdict(expect)
    fields |= {
        "case_id": case_id, "split": split, "turn": 0, "awaiting": None, "was_awaiting": None,
        "said_yes": False, "lines_written": 0, "model_failure": None, "budget_exceeded": None,
        "tier": "rules",
    }  # fmt: skip
    record = {"kind": "eval_turn", "fields": fields, "total_ms": 12.0, "spans": []}
    return json.dumps(record)

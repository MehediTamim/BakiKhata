"""Read eval case files into checked cases, and write a case back as one JSON line.
Errors name the case id and field only, so a bad line never leaks its text."""

import dataclasses
import json
from pathlib import Path
from typing import Any

from eval.parse import parse_line, parse_shop
from eval.rules import CaseError, validate
from eval.schema import DEFAULT_NOW, Case, Customer, Expectation, Seed

__all__ = ["CaseError", "load_cases", "load_shop", "parse_line", "to_line", "validate"]


def load_shop(path: Path) -> tuple[Customer, ...]:
    try:
        return parse_shop(path.read_text(encoding="utf-8-sig"))
    except CaseError as err:
        raise CaseError("shop", err.field, path, 0) from None


def load_cases(path: Path, customer_ids: frozenset[str] | None = None) -> list[Case]:
    ids = (
        customer_ids
        if customer_ids is not None
        else frozenset(c.id for c in load_shop(path.parent / "shop.json"))
    )
    cases: list[Case] = []
    try:
        with path.open(encoding="utf-8-sig") as handle:
            for number, text in enumerate(handle, start=1):
                if not text.strip():
                    continue
                try:
                    case = parse_line(text)
                    validate(case, ids)
                except CaseError as err:
                    raise CaseError(err.case_id, err.field, path, number) from None
                cases.append(case)
    except UnicodeDecodeError:
        raise CaseError("?", "encoding", path, 0) from None
    return cases


def _expect(e: Expectation | None) -> dict[str, Any] | None:
    return None if e is None else dataclasses.asdict(e)


def _seed(seed: Seed) -> dict[str, Any]:
    return {
        "balances": seed.balances,
        "today": [dataclasses.asdict(s) for s in seed.today],
        "extra_customers": [dataclasses.asdict(c) for c in seed.extra_customers],
    }


def to_line(case: Case) -> str:
    """One JSON line; a one-turn case at after_s 0 uses the say/expect shorthand.
    Optional keys are written only when they differ from their defaults."""
    short = len(case.turns) == 1 and case.turns[0].after_s == 0
    body: dict[str, Any] = {"id": case.id}
    if short:
        body["say"] = case.turns[0].say
    else:
        body["turns"] = [
            {"say": t.say, "after_s": t.after_s, "expect": _expect(t.expect)} for t in case.turns
        ]
    body |= {"language": case.language, "tags": sorted(case.tags), "group_id": case.group_id,
             "source": case.source, "verified_by": case.verified_by}  # fmt: skip
    if short:
        body["expect"] = _expect(case.turns[0].expect)
    if case.seed != Seed():
        body["seed"] = _seed(case.seed)
    optional = {"twin_of": case.twin_of, "variant_of": case.variant_of, "note": case.note}
    body |= {k: v for k, v in optional.items() if v is not None}
    if case.now != DEFAULT_NOW:
        body["now"] = case.now
    return json.dumps(body, ensure_ascii=False)

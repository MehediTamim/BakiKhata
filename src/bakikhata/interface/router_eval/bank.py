"""Turns train cases into example-bank rows, answers derived by code, never by a model.
A case is an example only when its customer and amount are written out in the sentence."""

import json
from collections.abc import Sequence
from pathlib import Path

from eval.schema import Case, Customer, Expectation

from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.language.normalize import normalize
from bakikhata.infrastructure.examples.vector_index import BankRow

_USABLE = frozenset({"do", "decline"})


def _forms(customer: Customer) -> list[str]:
    names = (customer.name_bn, customer.name_latin, customer.nickname_bn, customer.nickname_latin)
    return [normalize(n) for n in names if n]


def _customer_text(expect: Expectation, sentence: str, shop: dict[str, Customer]) -> str | None:
    """The quoted customer, "" when the label has none, None when it is not in the sentence."""
    if expect.new_customer_name is not None:
        name = normalize(expect.new_customer_name)
        return name if name and name in sentence else None
    if expect.customer is None:
        return ""
    known = shop.get(expect.customer)
    found = [f for f in _forms(known) if f and f in sentence] if known else []
    return max(found, key=len) if found else None


def _amount_text(expect: Expectation, sentence: str) -> str | None:
    if expect.amount is None:
        return ""
    token = str(expect.amount)
    return token if token in sentence.split() else None


def _expectation(case: Case) -> Expectation | None:
    if len(case.turns) != 1:
        return None
    expect = case.turns[0].expect
    usable = expect is not None and expect.behaviour in _USABLE and expect.intent is not None
    return expect if usable else None


def bank_row(case: Case, shop: tuple[Customer, ...]) -> BankRow | None:
    expect = _expectation(case)
    if expect is None or expect.intent is None:
        return None
    sentence = normalize(case.turns[0].say)
    known = {c.id: c for c in (*shop, *case.seed.extra_customers)}
    customer = _customer_text(expect, sentence, known)
    amount = _amount_text(expect, sentence)
    if customer is None or amount is None:
        return None
    intent = Intent.OTHER if expect.behaviour == "decline" else Intent(expect.intent)
    answer = json.dumps(
        {"intent": intent.value, "customer_text": customer, "amount_text": amount},
        ensure_ascii=False,
    )
    return BankRow(case.id, case.group_id, intent, sentence, answer)


def write_bank(rows: Sequence[BankRow], path: Path) -> None:
    lines = [
        json.dumps(
            {
                "case_id": r.case_id,
                "group_id": r.group_id,
                "intent": r.intent.value,
                "message": r.message,
                "answer": r.answer,
            },
            ensure_ascii=False,
        )
        for r in sorted(rows, key=lambda r: r.case_id)
    ]
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")

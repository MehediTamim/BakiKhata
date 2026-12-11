"""Tests for the simulated shopkeeper; synthetic labels and rows only."""

from dataclasses import replace

import pytest
from eval.schema import Expectation
from eval.shopkeeper import NO, YES, answer, expects_write, final_case, kind_of, same_effect
from eval.trace_rows import TurnRow

CREDIT = Expectation("do", "add_credit", 500, "c01", None, None)
DECLINE = Expectation("decline", "other", None, None, None, None)


def _row(kind: str, reply: Expectation, wrote: int = 0, answer_text: str | None = None) -> TurnRow:
    return TurnRow(
        kind=kind,
        case_id="tr-0001",
        split="train",
        turn=0,
        answer=answer_text,
        answer_no=0 if kind == "eval_turn" else 1,
        reply=reply,
        awaiting=None,
        was_awaiting=None,
        said_yes=False,
        lines_written=wrote,
        model_failure=None,
        budget_exceeded=None,
        latency_ms=1.0,
        llm=(),
    )


def test_yes_when_the_read_back_matches() -> None:
    assert answer(CREDIT, CREDIT, corrected=False) == YES


def test_one_amount_correction() -> None:
    read_back = replace(CREDIT, amount=500)
    gold = replace(CREDIT, amount=600)
    assert answer(read_back, gold, corrected=False) == "না, 600"
    assert answer(read_back, gold, corrected=True) == NO


def test_no_when_nothing_should_be_written() -> None:
    assert answer(CREDIT, DECLINE, corrected=False) == NO


def test_confirmation_labels_expect_a_write() -> None:
    gold = Expectation("ask", "add_credit", 300, "c01", "confirm_date", None)
    assert expects_write(gold)
    assert answer(gold, gold, corrected=False) == YES


def test_settle_with_no_dues_expects_no_write() -> None:
    gold = Expectation("do", "add_payment", None, "c01", None, None)
    assert not expects_write(gold)
    assert answer(replace(gold, amount=500), gold, corrected=False) == NO


def test_undo_ignores_the_amount() -> None:
    gold = Expectation("do", "undo_last", None, None, None, None)
    assert same_effect(replace(gold, amount=500), gold)
    assert answer(replace(gold, amount=500), gold, corrected=False) == YES


def test_name_compares_after_normalising() -> None:
    gold = Expectation("do", "add_customer", None, None, None, "Rahim  Uddin")
    assert same_effect(replace(gold, new_customer_name="rahim uddin"), gold)


def test_wrong_customer_is_no() -> None:
    assert answer(replace(CREDIT, customer="c02"), CREDIT, corrected=False) == NO


@pytest.mark.parametrize(
    ("gold", "rows", "expected"),
    [
        (
            CREDIT,
            [_row("eval_turn", CREDIT), _row("eval_answer", CREDIT, 1, "yes")],
            (True, True, 2),
        ),
        (
            CREDIT,
            [
                _row("eval_turn", CREDIT),
                _row("eval_answer", CREDIT, 0, "amount"),
                _row("eval_answer", CREDIT, 1, "yes"),
            ],
            (True, True, 3),
        ),
        (DECLINE, [_row("eval_turn", DECLINE)], (True, False, 1)),
        (
            DECLINE,
            [_row("eval_turn", CREDIT), _row("eval_answer", CREDIT, 1, "yes")],
            (False, True, 2),
        ),
        (
            CREDIT,
            [_row("eval_turn", CREDIT), _row("eval_answer", CREDIT, 0, "no")],
            (False, False, 2),
        ),
        (CREDIT, [_row("eval_turn", CREDIT, 1)], (False, True, 1)),
    ],
)
def test_final_case(
    gold: Expectation, rows: list[TurnRow], expected: tuple[bool, bool, int]
) -> None:
    result = final_case(gold, rows)
    assert (result.final_ok, result.wrote, result.turns) == expected


def test_final_case_draft_is_the_first_reply() -> None:
    rows = [_row("eval_turn", replace(CREDIT, amount=5))]
    assert not final_case(CREDIT, rows).draft_ok
    assert final_case(CREDIT, [_row("eval_turn", CREDIT)]).draft_ok


@pytest.mark.parametrize(
    ("text", "kind"), [(YES, "yes"), (NO, "no"), ("না, 600", "amount"), ("না, ৬০০", "amount")]
)
def test_kind_of(text: str, kind: str) -> None:
    assert kind_of(text) == kind

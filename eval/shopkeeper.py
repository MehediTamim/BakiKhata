"""The simulated shopkeeper: answers a read-back from the label, never a question.
Stdlib only; final_case turns a case's trace rows into the scorer's CaseFinal."""

from collections.abc import Sequence
from typing import Final

from eval.metrics import CaseFinal, exact_label, name_key
from eval.schema import AMOUNT_INTENTS, ENTRY_INTENTS, Expectation
from eval.trace_rows import TurnRow

YES: Final = "হ্যাঁ"
NO: Final = "না"
_CONFIRMS: Final = frozenset({"confirm_date", "confirm_duplicate", "confirm_overpayment"})
_ACTIONS: Final = frozenset({"undo_last", "correct_last", "add_customer"})


def expects_write(gold: Expectation) -> bool:
    if gold.behaviour == "do":
        return gold.intent in _ACTIONS or (gold.intent in ENTRY_INTENTS and gold.amount is not None)
    return gold.behaviour == "ask" and gold.ask_for in _CONFIRMS


def _same_target(read_back: Expectation, gold: Expectation) -> bool:
    return (
        read_back.intent == gold.intent
        and read_back.customer == gold.customer
        and name_key(read_back.new_customer_name) == name_key(gold.new_customer_name)
    )


def same_effect(read_back: Expectation, gold: Expectation) -> bool:
    if not _same_target(read_back, gold):
        return False
    return gold.intent not in AMOUNT_INTENTS or read_back.amount == gold.amount


def answer(read_back: Expectation, gold: Expectation, corrected: bool) -> str:
    if not expects_write(gold):
        return NO
    if same_effect(read_back, gold):
        return YES
    only_amount = _same_target(read_back, gold) and gold.amount is not None
    return f"{NO}, {gold.amount}" if only_amount and not corrected else NO


def kind_of(text: str) -> str:
    if text == YES:
        return "yes"
    return "no" if text == NO else "amount"


def final_case(gold: Expectation, rows: Sequence[TurnRow]) -> CaseFinal:
    first, answers = rows[0], rows[1:]
    writer = next((i for i, r in enumerate(rows) if r.lines_written > 0), None)
    wrote = writer is not None
    confirmed = writer is not None and writer > 0 and rows[writer].answer == "yes"
    final_ok = (wrote and confirmed) if expects_write(gold) else not wrote
    turns = 1 + (len(answers) if writer is None else writer)
    return CaseFinal(exact_label(first.reply, gold), final_ok, wrote, turns)

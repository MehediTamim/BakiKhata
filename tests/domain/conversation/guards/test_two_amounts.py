"""Two amounts in one entry ask which one."""

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.guards.two_amounts import check_two_amounts
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import read

_TWO = "করিমের ৩০০ টাকা আর 400 টাকা বাকি লেখো"


def test_two_amounts_ask_for_one_entry() -> None:
    assert check_two_amounts(read(_TWO, Intent.ADD_CREDIT)) == AskFor(AskField.ONE_ENTRY)


def test_one_amount_passes() -> None:
    assert check_two_amounts(read("করিমের ৩০০ টাকা বাকি লেখো", Intent.ADD_CREDIT)) == Pass()


def test_correction_with_two_amounts_passes() -> None:
    assert check_two_amounts(read(_TWO, Intent.CORRECT_LAST)) == Pass()

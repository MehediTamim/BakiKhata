"""The model and the verb lexicon must agree, or the app asks."""

import pytest

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.direction_agreement import check_direction, entry_kind
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import read
from bakikhata.domain.khata.entry import EntryKind

_CREDIT, _PAYMENT = Intent.ADD_CREDIT, Intent.ADD_PAYMENT


@pytest.mark.parametrize(
    ("intent", "text", "expected"),
    [
        (_CREDIT, "করিম ৫০০ টাকা বাকি নিল", EntryKind.CREDIT),
        (_PAYMENT, "করিম ৫০০ টাকা বাকি নিল", None),
        (_CREDIT, "করিম ৫০০", None),
        (_CREDIT, "৫০০ টাকা বাকি", EntryKind.CREDIT),
        (_PAYMENT, "করিম ৫০০ দিল না", None),
        (_PAYMENT, "করিম ৫০০ টাকা জমা দিল", EntryKind.PAYMENT),
        (Intent.BALANCE, "করিম ৫০০ টাকা বাকি নিল", None),
    ],
    ids=[
        "agree-credit",
        "disagree",
        "no-evidence",
        "noun-agrees",
        "negated",
        "agree-payment",
        "not-entry",
    ],
)
def test_entry_kind_agree_or_ask(intent: Intent, text: str, expected: EntryKind | None) -> None:
    assert entry_kind(read(text, intent)) is expected


def test_check_direction_asks_when_kind_is_unknown() -> None:
    assert check_direction(read("করিম ৫০০", _CREDIT)) == AskFor(AskField.DIRECTION)


def test_check_direction_passes_when_they_agree() -> None:
    assert check_direction(read("করিম ৫০০ টাকা বাকি নিল", _CREDIT)) == Pass()


def test_check_direction_ignores_non_entry_intents() -> None:
    assert check_direction(read("করিম কত বাকি", Intent.BALANCE)) == Pass()

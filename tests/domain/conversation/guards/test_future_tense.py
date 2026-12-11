"""Future and obligation verbs on an entry ask for the intent."""

import pytest

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.future_tense import check_future
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import read


@pytest.mark.parametrize(
    "text",
    [
        "রহিম ৫০০ টাকা শোধ করবে",
        "rahim 500 pay korte hobe",
        "rahim will pay 500",
        "kal 300 dibe",
        "আমি করিমকে ৫০০ দেব",
        "রহিমকে ৫০০ নিতে লাগবে",
    ],
    ids=["korbe", "korte-hobe", "will", "dibe", "first-person", "lagbe"],
)
def test_future_and_obligation_ask_for_intent(text: str) -> None:
    assert check_future(read(text, Intent.ADD_PAYMENT)) == AskFor(AskField.INTENT)


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("রহিম ৫০০ টাকা দিল", Intent.ADD_PAYMENT),
        ("রহিম আমাকে কত দেবে", Intent.BALANCE),
        ("করিম ৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT),
    ],
    ids=["past-entry", "question", "past-credit"],
)
def test_past_entries_and_questions_pass(text: str, intent: Intent) -> None:
    assert check_future(read(text, intent)) == Pass()

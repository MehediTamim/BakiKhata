"""A date in the past is confirmed on the read-back."""

import pytest

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.past_date import check_past_date, mentions_past
from bakikhata.domain.conversation.guards.result import Confirm, Pass
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import read


@pytest.mark.parametrize(
    "text",
    [
        "কাল করিম ৩০০ টাকা দিয়েছিল",
        "Sumon paid three hundred yesterday.",
        "Nasir ke last week 400 taka baki dilam",
        "গত সোমবার Shofiq 1000 টাকা দিয়েছে",
        "Hasan poroshu satshow taka dise",
        "করিম ৫ তারিখে ৫০০ দিল",
    ],
    ids=["kal", "yesterday", "last-week", "gato-somobar", "poroshu", "tarikh"],
)
def test_past_date_confirms(text: str) -> None:
    assert check_past_date(read(text, Intent.ADD_PAYMENT)) == Confirm(AskField.CONFIRM_DATE)


def test_today_passes() -> None:
    assert check_past_date(read("আজ করিম ৫০০ দিল", Intent.ADD_PAYMENT)) == Pass()


def test_non_entry_intent_passes() -> None:
    assert check_past_date(read("কাল কত বাকি ছিল", Intent.BALANCE)) == Pass()


@pytest.mark.parametrize("text", ["kalker entry ta cancel koro", "গতকালের এন্ট্রিটা বাতিল করে দাও"])
def test_mentions_past_for_reversals(text: str) -> None:
    assert mentions_past(read(text, Intent.UNDO_LAST).text)


def test_mentions_past_is_false_for_today() -> None:
    assert not mentions_past(read("শেষ এন্ট্রিটা বাতিল করো", Intent.UNDO_LAST).text)

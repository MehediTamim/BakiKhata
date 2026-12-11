"""Tests for reading a category from a sentence.
Blocked and regular words count; "new" counts only beside a category word."""

import pytest

from bakikhata.domain.customers.category_words import read_category, read_category_reply
from bakikhata.domain.khata.policy import Category


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("নতুন খদ্দের জামাল নিয়মিত ক্যাটাগরিতে যোগ করো", Category.REGULAR),
        ("কামালকে খাতায় যোগ করো ক্যাটাগরি নতুন", Category.NEW),
        ("রুবেল নামে একজন কাস্টমার খাতায় তোলো", None),
        ("মিজান নামে ব্লকড কাস্টমার যোগ করো", Category.BLOCKED),
        ("notun customer Selim add koro", None),
        ("Please add Tania Sultana as a new-category customer.", Category.NEW),
        ("Shiuli ke khatay add koro, category new", Category.NEW),
        ("নিয়মিত না নতুন ক্যাটাগরি", None),
    ],
)
def test_read_category(text: str, expected: Category | None) -> None:
    assert read_category(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("নতুন", Category.NEW), ("new।", Category.NEW), ("নিয়মিত", Category.REGULAR), ("hmm", None)],
)
def test_a_bare_reply_may_say_new(text: str, expected: Category | None) -> None:
    assert read_category_reply(text) == expected

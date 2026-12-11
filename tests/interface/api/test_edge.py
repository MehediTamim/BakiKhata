"""Tests for the text check at the API edge."""

import pytest

from bakikhata.interface.api.edge import EdgeRejected, clean_text


@pytest.mark.parametrize(
    "raw",
    ["", "   ", "😀😀", "\u200b\u200d", "।?!"],
    ids=["empty", "spaces", "emoji", "zero-width", "punctuation"],
)
def test_blank_or_symbol_only_text_is_empty(raw: str) -> None:
    with pytest.raises(EdgeRejected) as caught:
        clean_text(raw, 300)
    assert caught.value.reason == "text_empty"


def test_text_over_the_limit_is_too_long() -> None:
    with pytest.raises(EdgeRejected) as caught:
        clean_text("ক" * 301, 300)
    assert caught.value.reason == "text_too_long"
    assert "text_too_long" in str(caught.value)
    assert clean_text("ক" * 300, 300) == "ক" * 300


def test_limit_counts_after_stripping() -> None:
    assert clean_text(" " * 50 + "ক" * 300, 300) == "ক" * 300


def test_clean_text_strips_and_keeps_the_rest() -> None:
    assert clean_text("  করিম ৫০০ টাকা বাকি ", 300) == "করিম ৫০০ টাকা বাকি"
    assert clean_text("karim 500", 300) == "karim 500"

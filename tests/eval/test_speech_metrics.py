"""Tests for the stdlib speech metrics: normalisation, edit distance, intervals.
Numbers are checked against hand-computed values."""

import pytest
from eval.speech_metrics import (
    NumeralForm,
    char_errors,
    edit_distance,
    mcnemar_exact,
    normalize,
    numeral_form,
    wilson,
    word_errors,
)


def test_normalize_drops_punctuation_and_joiners() -> None:
    assert normalize("করিম, পাঁচশো টাকা।  ") == "করিম পাঁচশো টাকা"
    assert normalize("র‌য") == "রয"
    # precomposed U+09DC and the decomposed pair must score as the same letter
    assert normalize("\u09dc") == normalize("\u09a1\u09bc")


def test_edit_distance() -> None:
    assert edit_distance(list("kitten"), list("sitting")) == 3
    assert edit_distance([], ["a"]) == 1


def test_word_and_char_errors() -> None:
    assert word_errors("আমি ভাত খাই", "আমি খাই") == (1, 3)
    assert char_errors("আমি ভাত", "আমি ভাত") == (0, 6)


@pytest.mark.parametrize(
    ("text", "form"),
    [
        ("দুইশ চল্লিশ", NumeralForm.NO_DIGITS),
        ("২৪০ টাকা", NumeralForm.BANGLA_DIGITS),
        ("240 taka", NumeralForm.LATIN_DIGITS),
        ("২৪0", NumeralForm.MIXED_DIGITS),  # noqa: RUF001 -- mixed on purpose
    ],
)
def test_numeral_form(text: str, form: NumeralForm) -> None:
    assert numeral_form(text) is form


def test_wilson() -> None:
    assert wilson(0, 10) == pytest.approx((0.0, 0.2775), abs=1e-3)
    assert wilson(5, 10) == pytest.approx((0.2366, 0.7634), abs=1e-3)
    assert wilson(0, 0) == (0.0, 1.0)


@pytest.mark.parametrize(
    ("b", "c", "p"), [(0, 0, 1.0), (0, 6, 0.03125), (1, 5, 0.21875), (3, 3, 1.0)]
)
def test_mcnemar_exact(b: int, c: int, p: float) -> None:
    assert mcnemar_exact(b, c) == pytest.approx(p)

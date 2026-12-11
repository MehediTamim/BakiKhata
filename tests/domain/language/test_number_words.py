import unicodedata

import pytest
from hypothesis import given
from hypothesis import strategies as st

from bakikhata.domain.language.amounts import AmountReading, One, Unclear, read_amount
from bakikhata.domain.language.number_words import (
    BANGLA_0_99,
    FRACTION_PREFIXES,
    FRACTIONS,
    LATIN_WORDS,
    MAX_WORDS,
    MULTIPLIERS,
    to_words,
)
from bakikhata.domain.money import Taka


def test_every_bangla_word_0_to_99_is_unique_and_complete() -> None:
    canonical = [to_words(n) for n in range(100)]
    assert len(set(canonical)) == 100
    assert [BANGLA_0_99[word] for word in canonical] == list(range(100))
    assert set(BANGLA_0_99.values()) == set(range(100))


def test_every_word_key_is_in_nfc_so_normalized_text_matches_it() -> None:
    tables = [BANGLA_0_99, LATIN_WORDS, MULTIPLIERS, FRACTIONS, FRACTION_PREFIXES]
    keys = [key for table in tables for key in table]
    assert all(unicodedata.normalize("NFC", key) == key for key in keys)


def test_no_word_means_two_things() -> None:
    tables = [BANGLA_0_99, LATIN_WORDS, MULTIPLIERS, FRACTIONS, FRACTION_PREFIXES]
    keys = [key for table in tables for key in table]
    assert len(keys) == len(set(keys))


@pytest.mark.parametrize(
    ("variant", "value"),
    [("পাচ", 5), ("ছয়", 6), ("নয়", 9), ("পচিশ", 25), ("পঞ্চাস", 50), ("দু", 2)],
    ids=["pach", "choy", "noy", "pochish", "ponchas", "du"],
)
def test_common_spelling_variants_read(variant: str, value: int) -> None:
    assert BANGLA_0_99[variant] == value


@pytest.mark.parametrize(
    ("n", "words"),
    [
        (0, "শূন্য"),
        (100, "একশো"),
        (1250, "এক হাজার দুইশো পঞ্চাশ"),
        (1_50_000, "এক লাখ পঞ্চাশ হাজার"),
        (2_00_00_005, "দুই কোটি পাঁচ"),
    ],
    ids=["zero", "hundred-fused", "thousand-hundreds-tens", "lakh", "crore-skips-empty-groups"],
)
def test_to_words_renders_indian_groups(n: int, words: str) -> None:
    assert to_words(n) == words


@pytest.mark.parametrize("n", [-1, MAX_WORDS + 1], ids=["negative", "above-99-crore"])
def test_to_words_rejects_out_of_range(n: int) -> None:
    with pytest.raises(ValueError, match="to_words"):
        to_words(n)


@given(st.integers(min_value=1, max_value=MAX_WORDS))
def test_words_round_trip(n: int) -> None:
    # A trailing নয় after a number is read as "not", so 109 is never guessed.
    expected = Unclear("negation") if n % 100 == 9 and n > 9 else One(Taka(n))
    assert read_amount(to_words(n)) == expected


@pytest.mark.parametrize(
    ("n", "expected"),
    [(9, One(Taka(9))), (109, Unclear("negation")), (9_000, One(Taka(9_000)))],
    ids=["nine-alone", "trailing-noy", "noy-hajar"],
)
def test_words_round_trip_around_noy(n: int, expected: AmountReading) -> None:
    assert read_amount(to_words(n)) == expected

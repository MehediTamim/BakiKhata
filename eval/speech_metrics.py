"""Stdlib speech metrics: normalisation, WER/CER edit counts, numeral form, intervals.
Pure functions; nothing here reads a file or a clock."""

import math
import unicodedata
from collections.abc import Sequence
from enum import Enum

_BANGLA_DIGITS = frozenset("০১২৩৪৫৬৭৮৯")
_LATIN_DIGITS = frozenset("0123456789")


class NumeralForm(Enum):
    NO_DIGITS = "no_digits"
    BANGLA_DIGITS = "bangla_digits"
    LATIN_DIGITS = "latin_digits"
    MIXED_DIGITS = "mixed_digits"


def normalize(text: str) -> str:
    """Digits stay as written: the numeral form is measured, not hidden."""
    kept = (
        ch
        for ch in unicodedata.normalize("NFC", text)
        if not (unicodedata.category(ch).startswith("P") or unicodedata.category(ch) == "Cf")
    )
    return " ".join("".join(kept).lower().split())


def edit_distance(ref: Sequence[str], hyp: Sequence[str]) -> int:
    previous = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, start=1):
        current = [i]
        for j, h in enumerate(hyp, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (r != h)))
        previous = current
    return previous[-1]


def word_errors(ref: str, hyp: str) -> tuple[int, int]:
    ref_words = normalize(ref).split()
    return edit_distance(ref_words, normalize(hyp).split()), len(ref_words)


def char_errors(ref: str, hyp: str) -> tuple[int, int]:
    ref_chars = normalize(ref).replace(" ", "")
    return edit_distance(ref_chars, normalize(hyp).replace(" ", "")), len(ref_chars)


def numeral_form(text: str) -> NumeralForm:
    bangla = any(ch in _BANGLA_DIGITS for ch in text)
    latin = any(ch in _LATIN_DIGITS for ch in text)
    if bangla and latin:
        return NumeralForm.MIXED_DIGITS
    if bangla:
        return NumeralForm.BANGLA_DIGITS
    return NumeralForm.LATIN_DIGITS if latin else NumeralForm.NO_DIGITS


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / (1 << n))

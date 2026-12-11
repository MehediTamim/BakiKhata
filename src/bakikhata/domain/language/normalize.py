"""Turns raw shop text into one canonical shape before any rule reads it.
The step order is fixed: each step relies on the shape the one before it left."""

import re
import unicodedata
from collections.abc import Mapping
from types import MappingProxyType

from bakikhata.domain.language.amount_words import GLUED_FOLLOWERS

SPELLINGS: Mapping[str, str] = MappingProxyType(
    {
        "tk": "taka",
        "tk.": "taka",
        "taka": "taka",
        "tka": "taka",
        "takka": "taka",
        "hazar": "hajar",
        "hajaar": "hajar",
        "hazaar": "hajar",
        "lac": "lakh",
        "lakh": "lakh",
        "lak": "lakh",
        "kto": "koto",
        "koto": "koto",
    }
)

_INVISIBLE = re.compile(
    "[\u200b-\u200d\u2060\ufeff\u200e\u200f\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]"
)
_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
_DIGIT_GROUPS = re.compile("[0-9]+(?:,[0-9]+)+")
# 1,500 and 1,50,000 (Indian) or 1,500,000 (Western); 20,30 or 1,5000 is a list, not a number.
_THOUSANDS = re.compile("[1-9][0-9]{0,2}(?:(?:,[0-9]{2})*|(?:,[0-9]{3})*),[0-9]{3}")
_SPACED_PUNCTUATION = re.compile(f"([৳।?!,*{chr(0xD7)}])")
# tk.1500 splits; 2x500, x500 and 1e3 stay one token, so the reader sees the whole shape.
_LETTER_THEN_DIGIT = re.compile(r"(?<![0-9])([a-wyz]\.?)(?=[0-9])")
_DIGITS_THEN_BANGLA = re.compile(f"([0-9])([{chr(0x0980)}-{chr(0x09FF)}]+)")


def normalize(raw: str) -> str:
    text = _strip_invisible(raw)
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_BANGLA_DIGITS)
    text = _DIGIT_GROUPS.sub(_join_thousands, text)
    text = _lowercase_latin(text)
    text = _space_tokens(text)
    text = " ".join(text.split())
    return _canonical_spellings(text)


def _strip_invisible(text: str) -> str:
    return _INVISIBLE.sub("", text)


def _join_thousands(match: re.Match[str]) -> str:
    digits = match.group()
    return digits.replace(",", "" if _THOUSANDS.fullmatch(digits) else " ")


def _lowercase_latin(text: str) -> str:
    # Only ASCII letters, so Bangla and other scripts are left alone. NFC again because a
    # small letter can compose where the capital could not (w + ring -> U+1E98).
    return unicodedata.normalize("NFC", text.translate(_ASCII_LOWER))


def _space_tokens(text: str) -> str:
    text = _SPACED_PUNCTUATION.sub(r" \1 ", text)
    text = _LETTER_THEN_DIGIT.sub(r"\1 ", text)
    return _DIGITS_THEN_BANGLA.sub(_split_follower, text)


def _split_follower(match: re.Match[str]) -> str:
    # ৫০০টাকা and ২দিন split; ৫ই, ২০২৬সালে-like unknown endings stay glued and read as no number.
    digit, word = match.groups()
    return f"{digit} {word} " if word in GLUED_FOLLOWERS else match.group()


def _canonical_spellings(text: str) -> str:
    return " ".join(SPELLINGS.get(word, word) for word in text.split(" "))

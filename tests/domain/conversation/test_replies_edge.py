"""Tests for the Bangla edge texts: exact sentences, no Latin letters."""

import re

import pytest

from bakikhata.domain.conversation import replies_edge

EXPECTED = {
    "VOICE_OFF": "এখন ভয়েস বন্ধ; লিখে বলুন",
    "TEXT_EMPTY": "কিছু লেখা পাইনি; আবার লিখুন",
    "TEXT_TOO_LONG": "লেখাটা অনেক লম্বা; ছোট করে লিখুন",
    "STALE_TAP": "এই প্রশ্নের উত্তর আগেই নেওয়া হয়েছে",
    "SLOW_DOWN": "একটু থেমে আবার বলুন",
    "BAD_REQUEST": "অনুরোধটা বোঝা যায়নি",
    "SOMETHING_WRONG": "একটা সমস্যা হয়েছে; খাতা দেখে নিন",
    "KHATA_UNREADABLE": "খাতা খোলা যায়নি",
    "KHATA_DAMAGED": "খাতা নষ্ট হয়েছে; কিছু লেখা হবে না",
}


@pytest.mark.parametrize("name", list(EXPECTED))
def test_edge_texts_are_bangla_and_exact(name: str) -> None:
    text = getattr(replies_edge, name)
    assert text == EXPECTED[name]
    assert not re.search(r"[A-Za-z]", text)

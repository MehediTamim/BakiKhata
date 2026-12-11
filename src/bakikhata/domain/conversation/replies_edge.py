"""Bangla texts for requests refused at the edge or after an unexpected failure.
Kept apart from replies.py, which holds the dialogue's own sentences."""

from typing import Final

VOICE_OFF: Final = "এখন ভয়েস বন্ধ; লিখে বলুন"
TEXT_EMPTY: Final = "কিছু লেখা পাইনি; আবার লিখুন"
TEXT_TOO_LONG: Final = "লেখাটা অনেক লম্বা; ছোট করে লিখুন"
STALE_TAP: Final = "এই প্রশ্নের উত্তর আগেই নেওয়া হয়েছে"
SLOW_DOWN: Final = "একটু থেমে আবার বলুন"
BAD_REQUEST: Final = "অনুরোধটা বোঝা যায়নি"
# After an unknown error the write may have landed, so send the shopkeeper to the khata.
SOMETHING_WRONG: Final = "একটা সমস্যা হয়েছে; খাতা দেখে নিন"
KHATA_UNREADABLE: Final = "খাতা খোলা যায়নি"
KHATA_DAMAGED: Final = "খাতা নষ্ট হয়েছে; কিছু লেখা হবে না"

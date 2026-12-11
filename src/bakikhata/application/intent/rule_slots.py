"""Slots and the reserved-word list the rule patterns share, built once.
A name slot is 1 to 3 name tokens; reserved words (time, question, verbs) never fill it."""

import re
import unicodedata
from typing import Final

from bakikhata.domain.language import direction_words as words


def nfc(items: set[str] | frozenset[str]) -> frozenset[str]:
    return frozenset(unicodedata.normalize("NFC", item) for item in items)


_TIME = {"আজ", "আজকে", "আজকের", "কাল", "কালকে", "গতকাল", "পরশু"}
_TIME |= {"aj", "ajke", "ajker", "kal", "kalke", "gotokal", "today", "yesterday"}
_QUESTION = {"কি", "কী", "কত", "কে", "কার", "ki", "koto", "kar"}
_MONEY = {"টাকা", "টাকার", "taka", "takar"}
_SETTLE = {"সব", "পুরো", "কাছে", "shob", "sob", "puro"}
_PARTICLES = {"আমাকে", "আমার", "amake", "amar", "er", "ke", "r"}
_MORE = {"আরও", "আরো", "aro", "arো"}  # "করিম আরও ৫০০": the name must stop at করিম
# Words that start or end a fixed tail: if a name could swallow them the capture would be wrong.
TAILS = {"যোগ", "করো", "add", "koro", "মোট", "আছে", "ache", "ase", "দাও", "dao"}

RESERVED: Final[frozenset[str]] = nfc(
    _TIME
    | _QUESTION
    | _MONEY
    | _SETTLE
    | _PARTICLES
    | _MORE
    | TAILS
    | words.NEGATIONS
    | words.FIRST_PERSON
    | words.CREDIT_VERBS
    | words.PAYMENT_VERBS
    | words.CREDIT_NOUNS
    | words.PAYMENT_NOUNS
)

# Bangla letters and signs without the digits U+09E6 to U+09EF, or Latin a-z . ' (\w misses signs).
_WORD_CHARS = rf"[{chr(0x980)}-{chr(0x9E5)}{chr(0x9F0)}-{chr(0x9FF)}a-z.']+"
_RESERVED_ALT = "|".join(sorted((re.escape(w) for w in RESERVED), key=len, reverse=True))
_NAME_TOKEN = rf"(?!(?:{_RESERVED_ALT})(?: |$)){_WORD_CHARS}"
NAME = rf"(?P<name>{_NAME_TOKEN}(?: {_NAME_TOKEN}){{0,2}})"
AMT = r"(?P<amount>[1-9][0-9]{0,6})"  # no leading zero, so a phone number never fills it
MONEY = r"(?: (?:টাকা|টাকার|taka|takar))?"
PARTICLE = r"(?: (?:er|ke|r))?"
TAIL = r"(?: [?।])?"


def alt(*alternatives: str) -> str:
    return "(?:" + "|".join(alternatives) + ")"

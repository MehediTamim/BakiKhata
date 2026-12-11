"""A date in the past on a new entry is confirmed on the read-back, never written silently.
mentions_past is shared with reversals, which stop at the day boundary."""

from itertools import pairwise

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import Confirm, Pass
from bakikhata.domain.conversation.intent import ENTRY_INTENTS
from bakikhata.domain.conversation.reading import Reading, tokens
from bakikhata.domain.language.amount_words import DATE_WORDS, MONTHS
from bakikhata.domain.language.number_runs import read_numbers

_PREFIXES = (
    "গতকাল", "কালকে", "কালকের", "পরশু", "গত",
    "yesterday", "gotokal", "poroshu", "goto", "kalker", "kalke",
)  # fmt: skip
_BARE = frozenset({"কাল", "kal"})
_LAST = frozenset({"last"})
_SPANS = frozenset({"week", "month"})
_DATE_AFTER = DATE_WORDS | MONTHS


def mentions_past(text: str) -> bool:
    found = tokens(text)
    if any(t in _BARE or t.startswith(_PREFIXES) for t in found):
        return True
    return any(_is_past_pair(a, b) for a, b in pairwise(found))


def _is_past_pair(first: str, second: str) -> bool:
    if first in _LAST and second in _SPANS:
        return True
    return second in _DATE_AFTER and _is_number(first)


def _is_number(token: str) -> bool:
    return any(not isinstance(item, str) for item in read_numbers([token]))


def check_past_date(reading: Reading) -> Confirm | Pass:
    if reading.intent in ENTRY_INTENTS and mentions_past(reading.text):
        return Confirm(AskField.CONFIRM_DATE)
    return Pass()

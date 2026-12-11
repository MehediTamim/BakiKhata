"""Future and obligation verbs ("শোধ করবে", "pay korte hobe") are not a record of what happened.
An entry that uses one asks what the shopkeeper wants."""

from itertools import pairwise

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.intent import ENTRY_INTENTS
from bakikhata.domain.conversation.reading import Reading, tokens
from bakikhata.domain.language import direction_words as words

_FUTURE = frozenset({
    "দিবে", "দেবে", "দিবেন", "দেবেন", "নিবে", "নেবে", "করবে", "করবেন",
    "dibe", "debe", "nibe", "nebe", "korbe", "will", "shall",
}) | words.FIRST_PERSON_FUTURE  # fmt: skip
_MUST_STEM = frozenset({"দিতে", "করতে", "dite", "korte"})
_MUST_END = frozenset({"হবে", "hobe"})
_NEED = frozenset({"লাগবে", "lagbe"})
_INFINITIVE_ENDINGS = ("তে", "te")


def check_future(reading: Reading) -> AskFor | Pass:
    if reading.intent not in ENTRY_INTENTS:
        return Pass()
    return AskFor(AskField.INTENT) if _is_future(tokens(reading.text)) else Pass()


def _is_future(found: tuple[str, ...]) -> bool:
    if _FUTURE.intersection(found):
        return True
    return any(_is_obligation(first, second) for first, second in pairwise(found))


def _is_obligation(first: str, second: str) -> bool:
    if first in _MUST_STEM and second in _MUST_END:
        return True
    verbs = words.CREDIT_VERBS | words.PAYMENT_VERBS
    return second in _NEED and (first in verbs or first.endswith(_INFINITIVE_ENDINGS))

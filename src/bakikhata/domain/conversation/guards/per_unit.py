"""A price per unit is not the total. Asks for the total instead of multiplying.
A payment said with the particle করে ("শোধ করে দিল ৫০০") is not a per-unit price."""

from fractions import Fraction

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import AskFor, Pass
from bakikhata.domain.conversation.intent import ENTRY_INTENTS
from bakikhata.domain.conversation.reading import Reading, tokens
from bakikhata.domain.language.amount_words import UNIT_WORDS
from bakikhata.domain.language.amounts import Unclear
from bakikhata.domain.language.number_runs import read_numbers

_PER_WORDS = frozenset({
    "প্রতি", "প্রতিটা", "প্রতিটি", "প্রত্যেক", "প্রত্যেকটা",
    "proti", "protita", "prottek", "pro", "per", "each", "every",
})  # fmt: skip
_UNITS = UNIT_WORDS | frozenset({"বস্তা", "bosta", "ta", "টা", "pack", "packs"})
_KORE = frozenset({"করে", "kore"})
_TAKA = frozenset({"টাকা", "taka"})
_CASE_ENDINGS = ("তে", "te", "এ", "e")
_LONE_CASE = frozenset({"e", "te", "এ", "তে"})


def check_per_unit(reading: Reading) -> AskFor | Pass:
    if reading.intent not in ENTRY_INTENTS:
        return Pass()
    if reading.amount == Unclear("multiply") or _is_per_unit(tokens(reading.text)):
        return AskFor(AskField.TOTAL)
    return Pass()


def _is_per_unit(found: tuple[str, ...]) -> bool:
    if _PER_WORDS.intersection(found):
        return True
    return any(_hits_at(found, i) for i in range(len(found)))


def _hits_at(found: tuple[str, ...], i: int) -> bool:
    token = found[i]
    if _is_number(token):
        return _kore_after(found, i) or _unit_after_taka(found, i)
    return _is_unit(token) and _price_follows(found, i) and not _follows_number(found, i)


def _kore_after(found: tuple[str, ...], i: int) -> bool:
    after = found[i + 1 : i + 3]
    if after[:1] and after[0] in _TAKA:
        after = after[1:]
    return bool(after) and after[0] in _KORE


def _unit_after_taka(found: tuple[str, ...], i: int) -> bool:
    taka, unit = (*found[i + 1 : i + 3], "", "")[:2]
    return taka in _TAKA and _is_unit(unit)


def _price_follows(found: tuple[str, ...], i: int) -> bool:
    after = found[i + 1 : i + 3]
    if after and after[0] in _LONE_CASE:
        after = after[1:]
    return bool(after) and _is_number(after[0])


def _follows_number(found: tuple[str, ...], i: int) -> bool:
    return i > 0 and _is_number(found[i - 1])


def _is_unit(token: str) -> bool:
    if token in _UNITS:
        return True
    return token.endswith(_CASE_ENDINGS) and any(
        token.removesuffix(e) in _UNITS for e in _CASE_ENDINGS
    )


def _is_number(token: str) -> bool:
    return any(isinstance(item, Fraction) for item in read_numbers([token]))

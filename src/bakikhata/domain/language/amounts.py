"""Reads the taka amounts in one normalized sentence, by rules only.
Never guesses: approximate, decimal, zero and several amounts come back as such."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from itertools import pairwise
from typing import Literal

from bakikhata.domain.language import amount_words as words
from bakikhata.domain.language.number_runs import NEGATION_WORDS, read_numbers
from bakikhata.domain.language.number_words import BANGLA_0_99, MAX_WORDS, MULTIPLIERS
from bakikhata.domain.money import Taka


@dataclass(frozen=True, slots=True)
class One:
    amount: Taka


@dataclass(frozen=True, slots=True)
class NoAmount:
    pass


@dataclass(frozen=True, slots=True)
class Several:
    amounts: tuple[Taka, ...]


@dataclass(frozen=True, slots=True)
class WholeBalance:
    pass


@dataclass(frozen=True, slots=True)
class Unclear:
    reason: Literal["decimal", "zero", "approximate", "negation", "negative", "multiply"]


AmountReading = One | NoAmount | Several | WholeBalance | Unclear
_Item = Fraction | str


class _Role(Enum):
    """What the word after a number makes of it."""

    AMOUNT = "amount"
    UNSURE = "unsure"  # counts only beside a sure amount, and then the app asks
    NOT_AMOUNT = "not_amount"


# Ten or more digits in a row is a phone number, never taka.
_LONG_DIGITS = re.compile("[0-9]{10}")
_PHONE_MARK = "#phone"
# 500/- and 500/= are how prices are written; the mark ends the number.
_PRICE_TAIL = re.compile("(?<=[0-9])/[-=]")
_GLUED_MINUS = re.compile("(?<![0-9])-(?=[0-9])")
_GLUED_TIMES = re.compile(f"[0-9.]*[0-9][x{chr(0xD7)}*][0-9.]*|[x{chr(0xD7)}*][0-9][0-9.]*")


def read_amount(text: str) -> AmountReading:
    items = read_numbers(tokens := _tokens(text))
    early = _early_reading(items)
    if early is not None:
        return early
    roles = _roles(items)
    amounts = _amounts(roles)
    if _is_approximate(items, tokens, amounts):
        return Unclear("approximate")
    if not amounts:
        return _no_amount(tokens, roles)
    return _exact(amounts)


def _tokens(text: str) -> list[str]:
    text = _PRICE_TAIL.sub(" ", text)
    text = _GLUED_MINUS.sub(f" {words.GLUED_MINUS} ", text).replace("-", " - ")
    return [_PHONE_MARK if _LONG_DIGITS.search(t) else t for t in text.split()]


def _triples(items: list[_Item]) -> Iterator[tuple[_Item, _Item, _Item]]:
    padded: list[_Item] = [*items, "", ""]
    return zip(padded, padded[1:], padded[2:], strict=False)


def _roles(items: list[_Item]) -> list[tuple[Fraction, _Role]]:
    return [
        (item, _role(item, after, then))
        for item, after, then in _triples(items)
        if isinstance(item, Fraction)
    ]


def _amounts(roles: list[tuple[Fraction, _Role]]) -> list[Fraction]:
    if all(role is not _Role.AMOUNT for _, role in roles):
        return []  # an unsure number alone is never read as taka
    return [value for value, role in roles if role is not _Role.NOT_AMOUNT]


def _no_amount(tokens: list[str], roles: list[tuple[Fraction, _Role]]) -> AmountReading:
    # Any number that is not taka blocks the whole balance: "পুরো ৫ কেজি চাল নিল".
    whole = bool(words.WHOLE_WORDS.intersection(tokens))
    return WholeBalance() if whole and not roles else NoAmount()


def _role(value: Fraction, after: _Item, then: _Item) -> _Role:
    if not isinstance(after, str):
        return _Role.AMOUNT
    if after in words.PERIOD_WORDS and then in words.AFTER_PERIOD:
        return _period_role(value, after)
    if after in words.NON_AMOUNT:
        return _Role.NOT_AMOUNT
    if after in words.UNSURE:
        return _Role.UNSURE
    in_month = words.DAY_OF_MONTH[0] <= value <= words.DAY_OF_MONTH[1]
    if after in words.RANGE_GATED:  # "৩২ সপ্তাহ" is no day of a month, and no taka either
        return _Role.NOT_AMOUNT if in_month else _Role.UNSURE
    return _Role.NOT_AMOUNT if in_month and _is_ordinal_date(after, then) else _Role.AMOUNT


def _period_role(value: Fraction, after: str) -> _Role:
    # "৫০০ দিন পরে" may be "give 500 later": past a month of days the app asks.
    beyond_a_month = value > words.DAY_OF_MONTH[1]
    return _Role.UNSURE if after in words.DAY_WORDS and beyond_a_month else _Role.NOT_AMOUNT


def _is_ordinal_date(after: str, then: _Item) -> bool:
    # "৫ ই ডিসেম্বর", "৫ ই তারিখে": an ordinal ending before a month or a date word.
    return after in words.ORDINAL_ENDINGS and then in words.DATE_WORDS


def _early_reading(items: list[Fraction | str]) -> Unclear | None:
    if _is_multiplied(items):
        return Unclear("multiply")
    for previous, item, after in _triples(["", *items]):
        glued_minus = item == words.GLUED_MINUS and isinstance(after, Fraction)
        if glued_minus and not isinstance(previous, Fraction):
            return Unclear("negative")  # -500 is never an amount
        if isinstance(item, Fraction) and after in NEGATION_WORDS:
            return Unclear("negation")
    return None


def _is_multiplied(items: list[Fraction | str]) -> bool:
    # 2x500, 2 x 500, 5 pcs x 100: a product, which this reader never computes.
    for previous, item, after in _triples(["", *items]):
        if not isinstance(item, str):
            continue
        if _GLUED_TIMES.fullmatch(item):
            return True
        beside_a_number = isinstance(previous, Fraction) or isinstance(after, Fraction)
        if item in words.TIMES_SIGNS and beside_a_number:
            return True
    return False


def _is_approximate(
    items: list[Fraction | str], tokens: list[str], amounts: list[Fraction]
) -> bool:
    return (
        any(_is_about(item) for item in items if isinstance(item, str))
        or (bool(amounts) and _has_about_words(tokens))
        or any(
            isinstance(low, Fraction) and word in words.RANGE_WORDS and isinstance(high, Fraction)
            for low, word, high in _triples(items)
        )
        or any(MULTIPLIERS.get(a, 0) == MULTIPLIERS.get(b) for a, b in pairwise(tokens))
        or any(amount > MAX_WORDS for amount in amounts)
    )


def _is_about(word: str) -> bool:
    # হাজার পাঁচেক, দশেক, শখানেক: a number with -েক or -খানেক means "about".
    head = word.removesuffix("েক")
    return word.endswith("খানেক") or (head != word and (head in BANGLA_0_99 or head in MULTIPLIERS))


def _has_about_words(tokens: list[str]) -> bool:
    return bool(words.APPROXIMATE_WORDS.intersection(tokens)) or any(
        a in words.OF_WORDS and b in words.MORE_OR_LESS for a, b in pairwise(tokens)
    )


def _exact(amounts: list[Fraction]) -> AmountReading:
    if any(amount == 0 for amount in amounts):
        return Unclear("zero")
    if any(amount.denominator != 1 for amount in amounts):
        return Unclear("decimal")
    takas = tuple(Taka(amount.numerator) for amount in amounts)
    return One(takas[0]) if len(takas) == 1 else Several(takas)

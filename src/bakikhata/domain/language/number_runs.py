"""Turns each run of number tokens into one exact number, in the Indian order.
Other tokens pass through unchanged, so sentence rules can look at their neighbours."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType

from bakikhata.domain.language.number_words import (
    BANGLA_0_99,
    FRACTION_PREFIXES,
    FRACTIONS,
    LATIN_WORDS,
    MULTIPLIERS,
    WEAK_HUNDREDS,
)

# Straight after a number these mean "not", never 9.
NEGATION_WORDS = frozenset({"নয়", "noy", "noi"})
_TAKA_WORDS = frozenset({"টাকা", "টাকার", "taka", "৳"})


@dataclass(frozen=True, slots=True)
class _Value:
    amount: Fraction
    takes_unit: bool = False  # a Latin tens word: "twenty five"


@dataclass(frozen=True, slots=True)
class _Multiplier:
    factor: int


@dataclass(frozen=True, slots=True)
class _Offset:
    delta: Fraction


_Part = _Value | _Multiplier | _Offset
_WORDS: Mapping[str, _Part] = MappingProxyType(
    {w: _Value(Fraction(n)) for w, n in BANGLA_0_99.items()}
    | {w: _Value(Fraction(n), n in range(20, 100, 10)) for w, n in LATIN_WORDS.items()}
    | {w: _Value(v) for w, v in FRACTIONS.items()}
    | {w: _Multiplier(m) for w, m in MULTIPLIERS.items()}
    | {w: _Offset(d) for w, d in FRACTION_PREFIXES.items()}
)
_DIGITS = re.compile("৳?([0-9]+(?:[.][0-9]+)?)(k|tk|taka|৳)?")
_TEN = 10


def read_numbers(tokens: list[str]) -> list[Fraction | str]:
    items: list[Fraction | str] = []
    run = _Run()
    offset: Fraction | None = None
    for index, token in enumerate(tokens):
        previous = tokens[index - 1] if index else ""
        following = tokens[index + 1] if index + 1 < len(tokens) else ""
        parts = _read_token(token, previous, following, run.is_empty())
        if not parts:
            items += [*run.finish(), token]
            run, offset = _Run(), None
        for part in parts:
            if isinstance(part, _Offset):
                offset = part.delta
                continue
            done, run = run.take(part, offset)
            items += done
            offset = None
    return items + run.finish()


def _read_token(token: str, previous: str, following: str, run_empty: bool) -> tuple[_Part, ...]:
    if token in NEGATION_WORDS and not _nine_counts(previous, following, run_empty):
        return ()
    if token in WEAK_HUNDREDS and (previous in LATIN_WORDS or previous in FRACTIONS):
        return (_Multiplier(100),)
    if token in _WORDS:
        return (_WORDS[token],)
    match = _DIGITS.fullmatch(token)
    if match is not None:
        value = _Value(Fraction(match.group(1)))
        return (value, _Multiplier(1_000)) if match.group(2) == "k" else (value,)
    # পাঁচশো, আড়াইশো, দুইশ: a number word glued to "hundred".
    for suffix in ("শত", "শো", "শ"):
        head = _WORDS.get(token.removesuffix(suffix)) if token.endswith(suffix) else None
        if isinstance(head, _Value):
            return (head, _Multiplier(100))
    return ()


def _nine_counts(previous: str, following: str, run_empty: bool) -> bool:
    # নয় হাজার and "নয় টাকা" are nine; "পাঁচশো নয়" and "বাকি নয়" are "not".
    if following in MULTIPLIERS:
        return True
    if not run_empty:
        return False
    return previous in {"", *FRACTION_PREFIXES} or following in _TAKA_WORDS


@dataclass(frozen=True, slots=True)
class _Run:
    """One number being built in the Indian order: koti, lakh, hajar, sho, units."""

    total: Fraction = Fraction(0)
    pending: Fraction | None = None
    scale: int | None = None  # smallest multiplier so far; only smaller values may join
    takes_unit: bool = False

    def is_empty(self) -> bool:
        return self.pending is None and self.scale is None

    def finish(self) -> list[Fraction | str]:
        return [] if self.is_empty() else [self.total + (self.pending or 0)]

    def take(
        self, part: _Value | _Multiplier, offset: Fraction | None
    ) -> tuple[list[Fraction | str], "_Run"]:
        if isinstance(part, _Value):
            return self._add(_Value(part.amount + (offset or 0), part.takes_unit))
        if offset is None:
            return self._multiply(part.factor)
        done, run = self._add(_Value(1 + offset))  # সোয়া লাখ: 1.25 lakh
        more, run = run._multiply(part.factor)
        return done + more, run

    def _add(self, value: _Value) -> tuple[list[Fraction | str], "_Run"]:
        amount, pending = value.amount, self.pending
        if pending is None and (self.scale is None or amount < self.scale):
            return [], _Run(self.total, amount, self.scale, value.takes_unit)
        if self.takes_unit and pending is not None and 0 < amount < _TEN:
            return [], _Run(self.total, pending + amount, self.scale)
        return self.finish(), _Run(pending=amount, takes_unit=value.takes_unit)

    def _multiply(self, factor: int) -> tuple[list[Fraction | str], "_Run"]:
        if self.scale is None or factor < self.scale:
            base = Fraction(1) if self.pending is None else self.pending
            return [], _Run(total=self.total + base * factor, scale=factor)
        if self.pending is None:
            return [], _Run(total=self.total * factor, scale=factor)  # একশো কোটি
        return [self.total], _Run(total=self.pending * factor, scale=factor)

"""Decides credit or payment from the verbs of one normalized sentence.
Verbs decide, nouns are weak evidence; negation, conflict or unclear person gives none."""

from collections.abc import Container, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from itertools import pairwise
from types import MappingProxyType

from bakikhata.domain.language import direction_words as words


class Direction(Enum):
    CREDIT = "credit"
    PAYMENT = "payment"


class Strength(Enum):
    VERB = "verb"
    NOUN = "noun"


@dataclass(frozen=True, slots=True)
class DirectionReading:
    """A None direction means ambiguous or not found; the app then asks."""

    direction: Direction | None
    strength: Strength | None
    evidence: tuple[str, ...]


# A None direction in a hit is a verb whose person or sense makes the reading unsafe.
_Hit = tuple[Direction | None, str]

_VERBS: Mapping[str, Direction] = MappingProxyType({
    **dict.fromkeys(words.CREDIT_VERBS, Direction.CREDIT),
    **dict.fromkeys(words.PAYMENT_VERBS, Direction.PAYMENT),
})  # fmt: skip
_PHRASES: Mapping[str, Direction | None] = MappingProxyType({
    **dict.fromkeys(words.CREDIT_PHRASES, Direction.CREDIT),
    **dict.fromkeys(words.PAYMENT_PHRASES, Direction.PAYMENT),
    **dict.fromkeys(words.UNCLEAR_PHRASES, None),
})  # fmt: skip
_NOUNS: Mapping[str, Direction] = MappingProxyType({
    **dict.fromkeys(words.CREDIT_NOUNS, Direction.CREDIT),
    **dict.fromkeys(words.PAYMENT_NOUNS, Direction.PAYMENT),
})  # fmt: skip
_PAIR_VERBS: Mapping[Direction, frozenset[str]] = MappingProxyType({
    Direction.CREDIT: words.CREDIT_PAIR_VERBS,
    Direction.PAYMENT: words.PAYMENT_PAIR_VERBS,
})  # fmt: skip
_DIRECTION_WORDS = frozenset(_VERBS) | frozenset(_NOUNS) | words.GIVE_OR_TAKE
_EDGE_PUNCTUATION = ".:;'\"()[]-/"
_NOT_FOUND = DirectionReading(None, None, ())


def read_direction(text: str) -> DirectionReading:
    tokens = _tokens(text)
    negations = _negations(tokens)
    if negations:
        return DirectionReading(None, None, negations)
    verbs = _verb_hits(tokens)
    hits, strength = (verbs, Strength.VERB) if verbs else (_noun_hits(tokens), Strength.NOUN)
    unsafe = _unsafe_person(tokens, hits)
    if unsafe:
        return DirectionReading(None, None, unsafe)
    return _decide(hits, strength)


def _tokens(text: str) -> tuple[str, ...]:
    # Phone keyboards type the apostrophe as U+2019; the tables hold the ASCII one.
    text = text.replace("\N{RIGHT SINGLE QUOTATION MARK}", "'")
    stripped = (token.strip(_EDGE_PUNCTUATION) for token in text.split())
    return tuple(token for token in stripped if token)


def _negations(tokens: tuple[str, ...]) -> tuple[str, ...]:
    found = (
        token
        for previous, token in pairwise(("", *tokens))
        if token in words.NEGATIONS
        or token in words.NEGATED_FORMS
        or (token in words.NOY and previous in _DIRECTION_WORDS)
    )
    return tuple(dict.fromkeys(found))


def _verb_hits(tokens: tuple[str, ...]) -> list[_Hit]:
    hits: list[_Hit] = []
    second_of_pair = False
    for first, second in pairwise((*tokens, "")):
        if second_of_pair:
            second_of_pair = False
            continue
        pair = _pair_hit(first, second)
        second_of_pair = pair is not None
        if pair is not None:
            hits.append(pair)
        elif first in _VERBS:
            hits.append((_VERBS[first], first))
    return hits


def _pair_hit(first: str, second: str) -> _Hit | None:
    # "বাকি দিলাম" is credit though "দিলাম" alone is too, but "বাকি দিল" is not payment
    # like "দিল" alone, so the pair is read before the single words.
    phrase = f"{first} {second}"
    if phrase in _PHRASES:
        return _PHRASES[phrase], phrase
    if first in _NOUNS and second in words.GIVE_OR_TAKE:
        noun = _NOUNS[first]
        return (noun if second in _PAIR_VERBS[noun] else None), phrase
    return None


def _noun_hits(tokens: tuple[str, ...]) -> list[_Hit]:
    return [
        (_NOUNS[token], token)
        for token, following in pairwise((*tokens, ""))
        if token in _NOUNS and following not in words.NOUN_BLOCKERS
    ]


def _unsafe_person(tokens: tuple[str, ...], hits: list[_Hit]) -> tuple[str, ...]:
    # Sentence-level: who acts and toward whom decides safety, wherever the words sit.
    # First-person "got" (পেলাম) names the shop as the receiver, so it is not a payment out.
    paid = next((t for d, t in hits if d is Direction.PAYMENT and t not in words.GOT_1P), "")
    checks = (
        _both(_first(tokens, words.FIRST_PERSON), _first(tokens, words.PERSON_SENSITIVE)),
        _both(next(filter(_is_recipient, tokens), ""), paid),
        _both(_source(tokens), _first(tokens, words.SOURCE_TAKES)),
        _both(_first(tokens, words.OWN_SETTLE_ROOTS), _own_actor(tokens)),
        *(_both(_first(tokens, {marker}), _first(tokens, verbs))
          for marker, verbs in words.ENGLISH_MARKED.items()),
    )  # fmt: skip
    return next((check for check in checks if check), ())


def _first(tokens: Iterable[str], vocabulary: Container[str]) -> str:
    return next((token for token in tokens if token in vocabulary), "")


def _both(first: str, second: str) -> tuple[str, ...]:
    return (first, second) if first and second else ()


def _source(tokens: tuple[str, ...]) -> str:
    return next(
        (
            token
            for index, token in enumerate(tokens)
            if token in words.SOURCE_MARKERS and _owner(tokens[:index]) not in words.OWN_SOURCE
        ),
        "",
    )


def _owner(before: tuple[str, ...]) -> str:
    return next((token for token in reversed(before) if token not in words.SOURCE_NEAR), "")


def _own_actor(tokens: tuple[str, ...]) -> str:
    # A first-person verb form, or failing that a first-person pronoun when nothing says
    # the shop received ("আমি ... পেলাম").
    act = next(filter(_is_own_act, tokens), "")
    if act or _first(tokens, words.RECEIVED_1P):
        return act
    return _first(tokens, words.FIRST_PERSON)


def _is_own_act(token: str) -> bool:
    if token in words.RECEIVED_1P:
        return False
    return token in words.FIRST_PERSON_FUTURE or token.endswith(words.FIRST_PERSON_ENDINGS)


def _is_recipient(token: str) -> bool:
    if token in words.NOT_RECIPIENTS:
        return False
    return token in words.RECIPIENT_WORDS or token.endswith(words.RECIPIENT_SUFFIXES)


def _decide(hits: list[_Hit], strength: Strength) -> DirectionReading:
    if not hits:
        return _NOT_FOUND
    evidence = tuple(dict.fromkeys(token for _, token in hits))
    directions = {direction for direction, _ in hits}
    direction = directions.pop() if len(directions) == 1 else None
    if direction is None:
        return DirectionReading(None, None, evidence)
    return DirectionReading(direction, strength, evidence)

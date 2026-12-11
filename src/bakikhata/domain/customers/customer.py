"""A customer on the shop's list: identity, name and credit category.
Identity is a plain id string, so khata lines can refer to a customer without importing the book."""

import unicodedata
from dataclasses import dataclass
from typing import Literal, NewType

from bakikhata.domain.customers.honorifics import strip_honorifics
from bakikhata.domain.khata.policy import Category

CustomerId = NewType("CustomerId", str)

_BANGLA_DIGITS = range(0x09E6, 0x09F0)
_BANGLA_BLOCK = range(0x0980, 0x0A00)


def _is_name_char(char: str) -> bool:
    if char == " " or ("a" <= char.lower() <= "z" and char.isascii()):
        return True
    code = ord(char)
    in_bangla = code in _BANGLA_BLOCK and code not in _BANGLA_DIGITS
    return in_bangla and unicodedata.category(char)[0] in "LM"


@dataclass(frozen=True, slots=True)
class InvalidName:
    reason: Literal["empty", "too_long", "not_letters"]


@dataclass(frozen=True, slots=True)
class Name:
    value: str

    @staticmethod
    def parse(raw: str, max_chars: int) -> "Name | InvalidName":
        value = " ".join(raw.split())
        if not value:
            return InvalidName("empty")
        if not all(_is_name_char(char) for char in value):
            return InvalidName("not_letters")
        if not strip_honorifics(value):
            return InvalidName("empty")
        if len(value) > max_chars:
            return InvalidName("too_long")
        return Name(value)


@dataclass(frozen=True, slots=True)
class Customer:
    id: CustomerId
    name: Name
    spellings: tuple[str, ...]
    nickname: str | None
    phone: str | None
    category: Category

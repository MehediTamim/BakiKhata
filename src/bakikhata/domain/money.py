"""Money as whole taka in an int, never a float, so sums stay exact.
Negative values are allowed because an advance is a balance below zero."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True, order=True)
class Taka:
    value: int

    def __post_init__(self) -> None:
        # type() rather than isinstance(): bool is an int subclass and must not pass as money.
        if type(self.value) is not int:
            raise TypeError(f"Taka needs an int, got {type(self.value).__name__}")

    def __add__(self, other: "Taka") -> "Taka":
        if not isinstance(other, Taka):
            return NotImplemented
        return Taka(self.value + other.value)

    def __sub__(self, other: "Taka") -> "Taka":
        if not isinstance(other, Taka):
            return NotImplemented
        return Taka(self.value - other.value)

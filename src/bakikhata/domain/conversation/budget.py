"""Per-request budget: model calls, retries and wall time.
Spending returns a new Budget or Exceeded, so running out is a value, not an exception."""

from dataclasses import dataclass, replace
from typing import Literal

from bakikhata.domain.settings import BudgetLimits

Limit = Literal["llm_calls", "retries", "wall"]


@dataclass(frozen=True, slots=True)
class Exceeded:
    limit: Limit


@dataclass(frozen=True, slots=True)
class Budget:
    limits: BudgetLimits
    llm_calls: int = 0
    retries: int = 0

    def __post_init__(self) -> None:
        for name in ("llm_calls", "retries"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must not be negative")

    def spend_llm_call(self) -> "Budget | Exceeded":
        if self.llm_calls >= self.limits.max_llm_calls:
            return Exceeded("llm_calls")
        return replace(self, llm_calls=self.llm_calls + 1)

    def spend_retry(self) -> "Budget | Exceeded":
        if self.retries >= self.limits.max_retries:
            return Exceeded("retries")
        return replace(self, retries=self.retries + 1)


def check_wall(
    elapsed_s: float, lane: Literal["text", "voice"], limits: BudgetLimits
) -> Exceeded | None:
    if lane not in ("text", "voice"):
        raise ValueError(f"unknown lane: {lane!r}")
    cap = limits.max_wall_s_voice if lane == "voice" else limits.max_wall_s_text
    # Written as a positive test so NaN fails it and counts as exceeded.
    return None if 0 <= elapsed_s <= cap else Exceeded("wall")

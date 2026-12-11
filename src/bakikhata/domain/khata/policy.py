"""Credit policy: each customer's category sets the most they may owe.
Pure rules over Taka; payments are never blocked by policy."""

from dataclasses import dataclass
from enum import Enum

from bakikhata.domain.money import Taka
from bakikhata.domain.settings import CreditLimits


class Category(Enum):
    REGULAR = "regular"
    NEW = "new"
    BLOCKED = "blocked"


@dataclass(frozen=True, slots=True)
class Allowed:
    pass


@dataclass(frozen=True, slots=True)
class OverLimit:
    limit: Taka
    outstanding: Taka
    requested: Taka


@dataclass(frozen=True, slots=True)
class Blocked:
    pass


PolicyVerdict = Allowed | OverLimit | Blocked


def _limit_for(category: Category, limits: CreditLimits) -> Taka | None:
    """None for a blocked customer: no credit at all, whatever the outstanding."""
    match category:
        case Category.REGULAR:
            return limits.regular
        case Category.NEW:
            return limits.new
        case Category.BLOCKED:
            return None


def check_credit(
    category: Category, outstanding: Taka, requested: Taka, limits: CreditLimits
) -> PolicyVerdict:
    """Exactly at the limit is allowed; an advance (negative outstanding) leaves more room."""
    limit = _limit_for(category, limits)
    if limit is None:
        return Blocked()
    if outstanding + requested > limit:
        return OverLimit(limit, outstanding, requested)
    return Allowed()


def near_limit(category: Category, outstanding: Taka, limits: CreditLimits) -> bool:
    """At or above 80% of the limit; a blocked customer is flagged when owing anything at all."""
    limit = _limit_for(category, limits)
    if limit is None:
        return outstanding > Taka(0)
    # Integer cross-multiplication keeps 80% exact; a float ratio could round 79.99% up.
    return outstanding.value * 5 >= limit.value * 4

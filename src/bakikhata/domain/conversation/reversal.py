"""Which entry an undo or correction names, and the amounts a correction sentence carries.
Pure: today comes in as a value; only open entries from today can be a target."""

from dataclasses import dataclass
from datetime import datetime, tzinfo

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata import queries
from bakikhata.domain.khata.entry import Entry, EntryKind
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.language.amounts import AmountReading, One, Several
from bakikhata.domain.money import Taka


@dataclass(frozen=True, slots=True)
class Today:
    now: datetime
    tz: tzinfo


@dataclass(frozen=True, slots=True)
class Target:
    entry: Entry


@dataclass(frozen=True, slots=True)
class NothingToday:
    pass


@dataclass(frozen=True, slots=True)
class NoMatch:
    amount: Taka


@dataclass(frozen=True, slots=True)
class CorrectionAmounts:
    old: Taka | None
    new: Taka


def find_target(
    khata: Khata, customer: CustomerId | None, old_amount: Taka | None, today: Today
) -> Target | NothingToday | NoMatch:
    """Newest open entry of today for the customer and old amount, when given."""
    matching = [
        entry
        for entry in queries.open_today(khata.lines, today.now, today.tz)
        if (customer is None or entry.customer == customer)
        and (old_amount is None or entry.amount == old_amount)
    ]
    if matching:
        return Target(matching[-1])
    return NothingToday() if old_amount is None else NoMatch(old_amount)


def correction_amounts(reading: AmountReading) -> CorrectionAmounts | None:
    """One amount is the new one; several are old first, new last; anything else is no pair."""
    match reading:
        case One(amount):
            return CorrectionAmounts(None, amount)
        case Several(amounts):
            return CorrectionAmounts(amounts[0], amounts[-1])
        case _:
            return None


def after_reversal(khata: Khata, target: Entry) -> Taka:
    """The customer's balance once target is cancelled: a credit comes off, a payment goes back."""
    sign = -1 if target.kind is EntryKind.CREDIT else 1
    return Taka(khata.outstanding(target.customer).value + sign * target.amount.value)

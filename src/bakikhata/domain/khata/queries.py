"""Read-only questions over khata lines: balances and today's entries, replayed from the lines.
"Today" is the calendar day in the zone passed in (Asia/Dhaka), never the UTC day."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, tzinfo

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import CustomerAdded, Entry, EntryId, EntryKind, Line
from bakikhata.domain.money import Taka


def entries(lines: Sequence[Line]) -> tuple[Entry, ...]:
    return tuple(line for line in lines if isinstance(line, Entry))


def customers_added(lines: Sequence[Line]) -> tuple[CustomerAdded, ...]:
    return tuple(line for line in lines if isinstance(line, CustomerAdded))


def day_of(at: datetime, tz: tzinfo) -> date:
    # A naive time would make astimezone() read the machine's zone: an env read in disguise.
    if at.utcoffset() is None:
        raise ValueError("a khata time needs a timezone")
    return at.astimezone(tz).date()


def _signed(entry: Entry) -> int:
    return entry.amount.value if entry.kind is EntryKind.CREDIT else -entry.amount.value


def _effect(entry: Entry, by_id: dict[EntryId, Entry]) -> int:
    """Signed change to what the customer owes: credit up, payment down, reversal undoes."""
    if entry.kind is not EntryKind.REVERSAL:
        return _signed(entry)
    # record never reverses a reversal, so a target that is one (itself, or a cycle) is a corrupt
    # file; checking it here keeps the fold flat instead of recursing.
    target = by_id.get(entry.reverses) if entry.reverses is not None else None
    if target is None or target.kind is EntryKind.REVERSAL:
        raise ValueError(f"reversal {entry.id} names no credit or payment to reverse")
    return -_signed(target)


def outstanding(lines: Sequence[Line], customer: CustomerId) -> Taka:
    """Credits minus payments, net of reversals; negative means an advance."""
    all_entries = entries(lines)
    by_id = {entry.id: entry for entry in all_entries}
    mine = (entry for entry in all_entries if entry.customer == customer)
    return Taka(sum(_effect(entry, by_id) for entry in mine))


def entries_today(lines: Sequence[Line], now: datetime, tz: tzinfo) -> tuple[Entry, ...]:
    """Every money line of today, reversals included, in the order written."""
    today = day_of(now, tz)
    return tuple(entry for entry in entries(lines) if day_of(entry.at, tz) == today)


def open_today(lines: Sequence[Line], now: datetime, tz: tzinfo) -> tuple[Entry, ...]:
    """Today's credits and payments not yet reversed: the only entries undo or correction touch."""
    done = {entry.reverses for entry in entries(lines) if entry.reverses is not None}
    return tuple(
        entry
        for entry in entries_today(lines, now, tz)
        if entry.kind is not EntryKind.REVERSAL and entry.id not in done
    )


def last_entry(lines: Sequence[Line]) -> Entry | None:
    """The newest money line of any kind: the context a follow-up leans on."""
    all_entries = entries(lines)
    return all_entries[-1] if all_entries else None


def dues(
    lines: Sequence[Line], customers: tuple[CustomerId, ...]
) -> tuple[tuple[CustomerId, Taka], ...]:
    """Customers who owe now, largest first, ties by id. An advance or a zero is not a due."""
    owing = ((customer, outstanding(lines, customer)) for customer in customers)
    return tuple(
        sorted(
            ((customer, owed) for customer, owed in owing if owed.value > 0),
            key=lambda due: (-due[1].value, due[0]),
        )
    )


@dataclass(frozen=True, slots=True)
class DayTotals:
    credits: Taka
    payments: Taka
    count: int


def day_totals(lines: Sequence[Line], now: datetime, tz: tzinfo) -> DayTotals:
    """What went out on credit and what came in today, over the entries not reversed."""
    today = open_today(lines, now, tz)
    credits = sum(e.amount.value for e in today if e.kind is EntryKind.CREDIT)
    payments = sum(e.amount.value for e in today if e.kind is EntryKind.PAYMENT)
    return DayTotals(Taka(credits), Taka(payments), len(today))

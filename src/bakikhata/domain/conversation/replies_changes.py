"""Bangla read-backs and results for undo, correction and a new customer.
Takes primitives and returns text, so nothing here depends on the dialogue."""

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from bakikhata.domain.conversation import replies
from bakikhata.domain.conversation.replies import balances, bangla_digits, digits, genitive
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka

ALREADY_WRITTEN: Final = "লেখা হয়েছে"
REJECTED: Final = "ঠিক আছে, লেখা হয়নি। আবার বলুন"
RESTATE: Final = "আগেরটা লেখা হয়নি; একবারে পুরো কথাটা বলুন"
WRITE_FAILED: Final = "লেখা যায়নি"
TORN_NOTICE: Final = "শেষ লেখাটা হয়তো পুরো হয়নি; খাতা দেখে নিন"

_KIND_NOUN: Final = {
    EntryKind.CREDIT: "বাকি",
    EntryKind.PAYMENT: "জমা",
    EntryKind.REVERSAL: "ফেরত",
}
_CATEGORY_WORD: Final = {
    Category.NEW: "নতুন",
    Category.REGULAR: "নিয়মিত",
    Category.BLOCKED: "বন্ধ",
}


@dataclass(frozen=True, slots=True)
class Shown:
    """An earlier entry as the shopkeeper sees it, with the balance now and after the undo."""

    name: str
    kind: EntryKind
    amount: Taka
    at: datetime  # already in shop-local time
    before: Taka
    after: Taka
    show_time: bool = False  # set when several entries look alike, so a "no" can catch a wrong pick


def _shown_head(shown: Shown) -> str:
    """Name, plain amount and kind; the clock only when entries look alike."""
    amount = f"{digits(_positive(shown.amount).value)} টাকা"
    clock = f"{bangla_digits(f'{shown.at:%H:%M}')}-এর " if shown.show_time else ""
    return f"{genitive(shown.name)} {clock}{amount} {_KIND_NOUN[shown.kind]}"


def _positive(amount: Taka) -> Taka:
    if amount.value <= 0:
        raise ValueError(f"amount must be positive, got {amount.value}")
    return amount


def undo_read_back(shown: Shown) -> str:
    return f"{_shown_head(shown)} বাদ দিব? {balances(shown.before, shown.after)}"


def correction_read_back(shown: Shown, new_amount: Taka) -> str:
    if shown.kind is EntryKind.REVERSAL:
        raise ValueError("a reversal cannot be corrected")
    sign = 1 if shown.kind is EntryKind.CREDIT else -1
    after = Taka(shown.after.value + sign * _positive(new_amount).value)
    new = f"{digits(new_amount.value)} টাকা"
    return f"{_shown_head(shown)} বদলে {new} হবে? {balances(shown.before, after)}"


def customer_read_back(name: str, category: Category, limit: Taka) -> str:
    return (
        f"নতুন কাস্টমার {_named(name)}, ধরন {_CATEGORY_WORD[category]}, "
        f"সীমা {digits(_positive(limit).value)} টাকা। যোগ করব? হ্যাঁ?"
    )


def _named(name: str) -> str:
    if not name.strip():
        raise ValueError("name must not be empty")
    return name


def written_undo(name: str, kind: EntryKind, amount: Taka) -> str:
    return (
        f"{ALREADY_WRITTEN}: {genitive(name)} "
        f"{digits(_positive(amount).value)} টাকা {_KIND_NOUN[kind]} বাদ গেল"
    )


def written_correction(name: str, kind: EntryKind, old: Taka, new: Taka) -> str:
    return (
        f"{ALREADY_WRITTEN}: {genitive(name)} {digits(_positive(old).value)} টাকা "
        f"{_KIND_NOUN[kind]} বদলে {digits(_positive(new).value)} টাকা হল"
    )


def written_customer(name: str) -> str:
    return f"{ALREADY_WRITTEN}: নতুন কাস্টমার {_named(name)}"


def no_matching_entry(amount: Taka) -> str:
    return f"আজ {digits(_positive(amount).value)} টাকার কোনো হিসাব নেই"


def did_you_say(heard: str, read_back: str) -> str:
    return f"{replies.DID_YOU_SAY}: “{heard}”? {read_back}"

"""Every Bangla sentence the app speaks or shows; replies are always Bangla.
Takes primitives and returns text, so nothing here depends on the dialogue."""

from typing import Final

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.customers.customer import Customer
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.language.number_words import MAX_WORDS, to_words
from bakikhata.domain.money import Taka

DECLINE: Final = "এটা আমি করতে পারি না। বাকি, জমা বা হিসাব নিয়ে বলুন"
HANDOFF: Final = "এটা আমি বুঝতে পারছি না; আপনি নিজে খাতায় দেখে নিন"
DRAFT_CANCELLED: Final = "আগেরটা লেখা হয়নি"
QUESTION_EXPIRED: Final = "প্রশ্নের সময় শেষ, আগেরটা লেখা হয়নি"
NOTHING_TODAY: Final = "আজকের আর কিছু নেই"
PLEASE_WAIT: Final = "একটু অপেক্ষা করুন"
RERECORD: Final = "আবার রেকর্ড করুন"
DID_YOU_SAY: Final = "আপনি কি বললেন"

_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_VOWEL_ENDINGS = frozenset("ািীুূৃেৈোৌঅআইঈউঊঋএঐওঔ")
_KIND_VERB: Final = {
    EntryKind.CREDIT: "বাকি নিল",
    EntryKind.PAYMENT: "জমা দিল",
    EntryKind.REVERSAL: "ফেরত হল",
}
_ASK: Final = {
    AskField.AMOUNT: "কত টাকা?",
    AskField.CUSTOMER: "কার কথা বলছেন?",
    AskField.WHICH_CUSTOMER: "কোন জন?",
    AskField.DIRECTION: "বাকি নিল, না জমা দিল?",
    AskField.TOTAL: "মোট কত টাকা?",
    AskField.ONE_ENTRY: "একবারে একটা হিসাব বলুন",
    AskField.CONFIRM_NAME: "নামটা ঠিক আছে?",
    AskField.NEW_CUSTOMER: "নতুন কাস্টমার যোগ করব?",
    AskField.FULL_NAME: "পুরো নাম কী?",
    AskField.CATEGORY: "নতুন, না নিয়মিত?",
    AskField.INTENT: "কী করতে চান? বাকি, জমা, না হিসাব? পুরো কথাটা আবার বলুন",
    AskField.CONFIRM_DATE: "আজকের তারিখে লিখব?",
    AskField.CONFIRM_OVERPAYMENT: "বাকির চেয়ে বেশি জমা; অগ্রিম হিসেবে লিখব?",
    AskField.CONFIRM_DUPLICATE: "একই হিসাব এইমাত্র লেখা হয়েছে; আবার লিখব?",
    AskField.REPEAT: "আবার বলুন",
}


def bangla_digits(text: str) -> str:
    return text.translate(_DIGITS)


def digits(n: int) -> str:
    """Bangla digits with Indian grouping (1,00,000); the sign is the caller's job."""
    text = str(abs(n))
    head, tail = text[:-3], text[-3:]
    groups = [tail]
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return bangla_digits(",".join(groups))


def balance_text(amount: Taka) -> str:
    """A negative balance is an advance; it is spoken as a word, never with a minus sign."""
    if amount.value < 0:
        return f"অগ্রিম {digits(amount.value)}"
    return digits(amount.value)


def _name(name: str) -> str:
    if not name.strip():
        raise ValueError("name must not be empty")
    return name


def _positive(amount: Taka) -> Taka:
    if amount.value <= 0:
        raise ValueError(f"amount must be positive, got {amount.value}")
    return amount


def genitive(name: str) -> str:
    """The genitive: ফাতেমা -> ফাতেমার, করিম -> করিমের."""
    return _name(name) + ("র" if name[-1] in _VOWEL_ENDINGS else "ের")


def customer_name(customer: Customer, book: CustomerBook) -> str:
    """The name; if another customer shares it, the nickname or last phone digits."""
    name = customer.name.value
    shared = any(c.id != customer.id and c.name.value == name for c in book.customers)
    if not shared:
        return name
    if customer.nickname:
        return customer.nickname
    if customer.phone:
        return f"{name} ({bangla_digits(customer.phone[-3:])})"
    return name


def taka_text(amount: Taka) -> str:
    n = abs(amount.value)
    text = f"{digits(n)} টাকা"
    # A word form ending in a standalone "নয়" (nine) sounds like "not" when spoken.
    if 0 < n <= MAX_WORDS and n % 100 != 9:  # noqa: PLR2004
        return f"{text} ({to_words(n)})"
    return text


def now_balance(amount: Taka) -> str:
    """'বাকি ৮০০', or 'অগ্রিম ২০০' when the customer is in advance."""
    return balance_text(amount) if amount.value < 0 else f"বাকি {digits(amount.value)}"


def balances(before: Taka, after: Taka) -> str:
    return f"এখন {now_balance(before)} → হবে {balance_text(after)}। হ্যাঁ?"


# Five primitives are the interface the plan fixed; a wrapper object would only move them.
def read_back(  # noqa: PLR0913, PLR0917
    name: str, kind: EntryKind, amount: Taka, before: Taka, after: Taka
) -> str:
    return (
        f"{_name(name)} {taka_text(_positive(amount))} {_KIND_VERB[kind]}; "
        f"{balances(before, after)}"
    )


def settle_read_back(name: str, amount: Taka) -> str:
    shown = digits(_positive(amount).value)
    return f"{genitive(name)} পুরো বাকি {shown} টাকা শোধ; এখন বাকি {shown} → হবে ০। হ্যাঁ?"


def no_dues(name: str) -> str:
    return f"{genitive(name)} কোনো বাকি নেই"


def balance_reply(name: str, outstanding: Taka) -> str:
    if outstanding.value > 0:
        return f"{_name(name)} আপনাকে {digits(outstanding.value)} টাকা দেবে"
    if outstanding.value == 0:
        return no_dues(name)
    return f"আপনি {_name(name)}কে {digits(outstanding.value)} টাকা দেবেন (অগ্রিম)"


def written(name: str, kind: EntryKind, amount: Taka) -> str:
    return f"লেখা হয়েছে: {_name(name)} {digits(_positive(amount).value)} টাকা {_KIND_VERB[kind]}"


def refused_over_limit(name: str, limit: Taka, outstanding: Taka, requested: Taka) -> str:
    return (
        f"{genitive(name)} সীমা {digits(limit.value)} টাকা, এখন {now_balance(outstanding)}; "
        f"{digits(_positive(requested).value)} যোগ করা যাবে না"
    )


def refused_blocked(name: str) -> str:
    return f"{genitive(name)} নতুন বাকি বন্ধ আছে; লেখা হয়নি"


def refused_over_cap(amount: Taka, cap: Taka) -> str:
    return (
        f"{digits(_positive(amount).value)} টাকা এক হিসাবে "
        f"সর্বোচ্চ {digits(cap.value)} টাকার বেশি; লেখা হয়নি"
    )


def ask(field: AskField, options: tuple[str, ...] = ()) -> str:
    question = _ASK[field]
    return f"{question} {', '.join(options)}" if options else question

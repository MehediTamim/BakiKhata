"""The rules tier's full-sentence patterns over normalized text, written from train cases only.
A pattern answers only a clear phrasing; the name slot is quoted, never matched to a customer."""

__all__ = ["PATTERNS", "RESERVED", "Pattern"]

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

from bakikhata.application.intent.rule_slots import AMT, MONEY, NAME, PARTICLE, RESERVED, TAIL, alt
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.language.direction import Direction


@dataclass(frozen=True, slots=True)
class Pattern:
    id: str
    intent: Intent
    shape: re.Pattern[str]  # fullmatch on normalized text; groups "name" and "amount" when present
    direction: Direction | None  # set for entry patterns: the lexicon must read the same
    examples: tuple[str, ...]  # raw sentences this pattern must answer


def _pattern(key: tuple[str, Intent, Direction | None], body: str, examples: str) -> Pattern:
    """key is (id, intent, direction); examples are raw sentences joined by " | "."""
    shape = re.compile(unicodedata.normalize("NFC", body) + TAIL)
    return Pattern(key[0], key[1], shape, key[2], tuple(examples.split(" | ")))


_C, _P = Direction.CREDIT, Direction.PAYMENT
_TOOK_BN = alt("নিল", "নিলো", "নিলেন", "নিয়েছে", "নিয়েছেন", "নিছে", "নিসে", "নিয়ে গেল", "নিয়ে গেছে")
_TOOK_BL = alt("nilo", "nise", "nilen", "niyeche", "niye gelo", "niye gese")
_WRITE = alt("লেখো", "লিখো", "লিখে রাখো", "দাও", "likho", "lekho", "likhe rakho", "dao")
_PAID_BN = alt(
    "জমা দিল", "জমা দিলো", "জমা দিয়েছে", "শোধ করল", "শোধ করলো", "শোধ করেছে", "পরিশোধ করেছে",
    "দিল", "দিলো", "দিয়েছে", "দিয়ে গেল", "দিয়ে গেছে",
)  # fmt: skip
_PAID_BL = alt(
    "joma dilo", "joma dise", "shodh korlo", "shodh korse", "dilo", "dise", "diye gelo",
    "diye gese",
)  # fmt: skip
_SETTLED_BN = alt("শোধ করেছে", "শোধ করল", "শোধ করে দিল", "মিটিয়ে দিল", "মিটিয়ে দিয়েছে", "দিয়ে দিল")
_SETTLED_BL = alt("shodh korlo", "shodh korse", "shodh kore dilo", "clear kore dise", "clear korlo")
_BL_MONEY = f"{AMT}{MONEY}"

# fmt: off
PATTERNS: Final[tuple[Pattern, ...]] = (
    _pattern(("credit.took.bn", Intent.ADD_CREDIT, _C),
             f"{NAME} {_BL_MONEY}{alt(' মাল', ' জিনিস')}? "
             f"{alt('বাকি', 'বাকিতে', 'ধার', 'ধারে')} {_TOOK_BN}",
             "করিম ভাই ৫০০ টাকার বাকি নিল | জবা ৩০০ টাকা বাকি নিল"),
    _pattern(("credit.took.banglish", Intent.ADD_CREDIT, _C),
             f"{NAME} {_BL_MONEY} {alt('baki', 'bakite', 'dhar')} {_TOOK_BL}",
             "rahim 300 taka baki nilo"),
    _pattern(("credit.noun", Intent.ADD_CREDIT, _C),
             f"{NAME} {_BL_MONEY} {alt('বাকি', 'baki')}",
             "মিনা ১০০ বাকি | Joba 200 taka baki"),
    _pattern(("credit.write", Intent.ADD_CREDIT, _C),
             f"{NAME}{PARTICLE} {_BL_MONEY} {alt('বাকি', 'baki')} {_WRITE}",
             "করিমের ৫০০ টাকা বাকি লেখো | Nasir ke 400 taka baki dao"),
    _pattern(("credit.en", Intent.ADD_CREDIT, _C),
             f"{NAME} {alt('took', 'bought')}(?: goods| items)?(?: worth)? "
             f"{AMT}(?: taka)? on credit",
             "Fatema took goods worth 1200 on credit"),
    _pattern(("payment.bn", Intent.ADD_PAYMENT, _P),
             f"{NAME} {_BL_MONEY} {_PAID_BN}",
             "ফাতেমা ২০০ টাকা জমা দিল | করিম ভাই ৫০০ টাকা শোধ করল | নাসির ১৮০০ টাকা দিয়ে গেল"),
    _pattern(("payment.banglish", Intent.ADD_PAYMENT, _P),
             f"{NAME} {_BL_MONEY} {_PAID_BL}",
             "choto Rahim 200 taka dise | Dulal 450 taka joma dilo"),
    _pattern(("payment.en", Intent.ADD_PAYMENT, _P),
             f"{NAME} {alt('paid', 'repaid')} {AMT}(?: taka)?",
             "Dulal paid 450 taka | Mr. Nasir paid 450 taka"),
    _pattern(("settle.bn", Intent.ADD_PAYMENT, _P),
             f"{NAME} {alt('পুরো', 'সব')} {alt('টাকা', 'বাকি')} {_SETTLED_BN}",
             "জবেদা সব বাকি শোধ করেছে | ফাতেমা পুরো টাকা শোধ করে দিল | হাসান সব বাকি মিটিয়ে দিয়েছে"),
    _pattern(("settle.banglish", Intent.ADD_PAYMENT, _P),
             f"{NAME} {alt('puro', 'shob', 'sob')} {alt('taka', 'baki')} {_SETTLED_BL}",
             "Mina shob baki shodh korlo | Nasir shob taka shodh kore dilo"),
    _pattern(("balance.bn", Intent.BALANCE, None),
             f"{NAME} {alt('বাকি কত', 'কত বাকি')}(?: আছে)?",
             "করিমের বাকি কত | জবেদার কত বাকি | ছোট রহিমের বাকি কত"),
    _pattern(("balance.bn.give", Intent.BALANCE, None),
             f"{NAME}(?: আমাকে)?(?: মোট)? কত(?: টাকা)? দেবে",
             "মিনা কত দেবে? | করিম আমাকে কত দেবে | ফাতেমা আমাকে মোট কত টাকা দেবে"),
    _pattern(("balance.bn.owe", Intent.BALANCE, None),
             f"{NAME} কাছে(?: আমার)? কত {alt('পাব', 'পাওনা')}",
             "করিম ভাইয়ের কাছে কত পাব? | হাসানের কাছে আমার কত পাওনা"),
    _pattern(("balance.banglish", Intent.BALANCE, None),
             f"{NAME}{PARTICLE} {alt('(?:koto baki|baki koto)(?: ache| ase)?', 'amake koto dibe')}",
             "rahim koto baki ase | Nasir amake koto dibe"),
    _pattern(("balance.en", Intent.BALANCE, None),
             f"how much {alt('does', 'will')} {NAME} {alt('owe(?: me)?', 'pay me')}",
             "How much does Fatema owe? | How much will Hasan pay me?"),
    _pattern(("list_dues", Intent.LIST_DUES, None),
             alt("কার কার বাকি আছে", "কে কে বাকি আছে", "(?:সব )?বাকির (?:লিস্ট|তালিকা)(?: দাও)?",
                 "dues list", "baki list(?: dao)?", "kar kar baki ache", "who owes(?: money| me)?"),
             "কার কার বাকি আছে | বাকির তালিকা দাও | dues list"),
    _pattern(("daily", Intent.DAILY_SUMMARY, None),
             alt("আজকের (?:হিসাব|মোট)(?: দেখাও| দাও| বলো)?",
                 "ajker (?:hisab|hishab)(?: dekhao| dao| bolo)?",
                 "(?:what's )?today's (?:summary|total)"),
             "আজকের হিসাব দেখাও | ajker hisab dekhao | What's today's total?"),
    _pattern(("undo.bn", Intent.UNDO_LAST, None),
             alt(f"{alt('শেষেরটা', 'শেষটা', 'শেষ এন্ট্রিটা', 'আগেরটা')} "
                 f"{alt('বাদ দাও', 'বাতিল করো', 'কেটে দাও', 'আনডু করো')}", "আনডু"),
             "শেষেরটা বাদ দাও | শেষ এন্ট্রিটা বাতিল করো"),
    _pattern(("undo.en", Intent.UNDO_LAST, None),
             alt("last(?: entry)? ta (?:cancel|undo) koro",
                 "undo(?: that)?(?: last(?: one| entry)?)?"),
             "last entry ta undo koro | Undo that last one"),
    _pattern(("add_customer", Intent.ADD_CUSTOMER, None),
             f"{alt('নতুন কাস্টমার', 'নতুন খদ্দের', 'notun customer', 'new customer', 'add customer')}"
             f" {NAME}(?: যোগ করো| add koro)?",
             "নতুন কাস্টমার নাসির উদ্দিন | add customer Jhorna"),
)
# fmt: on

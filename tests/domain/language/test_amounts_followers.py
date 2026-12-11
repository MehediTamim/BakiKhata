"""The word after a number is a non-amount, an unsure clock word, or range-gated.
Rows are raw shop text, read through normalize, so glued digits are covered too."""

import unicodedata

import pytest

from bakikhata.domain.language import amount_words as words
from bakikhata.domain.language.amounts import (
    AmountReading,
    NoAmount,
    One,
    Several,
    WholeBalance,
    read_amount,
)
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka


def one(n: int) -> One:
    return One(Taka(n))


def several(*amounts: int) -> Several:
    return Several(tuple(Taka(n) for n in amounts))


NOT_ONE = None  # marks rows where anything but a single amount is safe

ROWS: list[tuple[str, str, AmountReading | None]] = [
    # A. Non-amount followers, no cap.
    ("din-pore-45", "৪৫ দিন পরে দিবে", NoAmount()),
    ("ghonta-pore-48", "৪৮ ঘন্টা পরে দিবে", NoAmount()),
    ("minute-pore-90", "৯০ মিনিট পরে", NoAmount()),
    ("ghonta-standard-spelling", "৩ ঘণ্টা পরে দিবে", NoAmount()),
    ("diner-40", "৪০ দিনের বাকি", NoAmount()),  # noqa: RUF001 (Bangla digits are data)
    ("masher-36", "৩৬ মাসের কিস্তি", NoAmount()),
    ("tarikhe-32", "৩২ তারিখে", NoAmount()),
    ("tarikhe-latin-32", "32 tarikhe", NoAmount()),
    ("shale-1899", "১৮৯৯ সালে", NoAmount()),
    ("shale-2101", "২১০১ সালে", NoAmount()),
    ("shale-2026", "২০২৬ সালে", NoAmount()),
    ("month-with-e", "৫ ডিসেম্বরে দিবে", NoAmount()),
    ("month-with-te", "১৫ জানুয়ারিতে দিবে", NoAmount()),
    ("glued-ordinal-month", "৫ই ডিসেম্বর", NoAmount()),
    ("bar-count", "৩ বার বলেছি", NoAmount()),
    # B. টার and টায়: never One alone; Several beside another amount.
    ("tar-25", "২৫ টার", NoAmount()),
    ("tar-24", "২৪ টার", NoAmount()),
    ("tay-0", "০ টায়", NoAmount()),
    ("glued-tay-30", "৩০টায়", NoAmount()),
    ("glued-tay-500", "৫০০টায় দিলাম", NoAmount()),
    ("glued-tar-clock", "৫টার সময় আসবে", NoAmount()),
    ("tay-beside-amount", "২০০ বাকি, ২০ টায় দিলাম", several(200, 20)),
    ("glued-tay-beside-amount", "২০০ বাকি, ২০টায় দিলাম", several(200, 20)),
    ("glued-tar-then-price", "২৫টার দাম ৫০০", several(25, 500)),
    ("tay-beside-taka", "২০০ টাকা বাকি, ৫০০ টায় দিলাম", several(200, 500)),
    ("tay-beside-whole-word", "সব ৫০০ টায় দিলাম", NoAmount()),
    # Amounts that must survive a date or a span beside them.
    ("mash-pore-then-amount", "২০০ বাকি, ৫ মাস পরে দিবে", one(200)),
    ("soptaho-pore-then-amount", "৫ সপ্তাহ পরে ৫০০", one(500)),
    ("diner-then-amount", "১০ দিনের মধ্যে ৫০০ দিবে", one(500)),
    ("shale-then-amount", "১৯০০ সালে ৫০০", one(500)),
    ("month-e-then-amount", "৫ ডিসেম্বরে ৫০০ দিবে", one(500)),
    ("month-then-amount", "৫ ডিসেম্বর ৫০০ দিবে", one(500)),
    ("din-pore-then-amount", "২ দিন পরে ৫০০ দিবে", one(500)),
    ("din-is-give", "৫০০ দিন", one(500)),
    ("glued-takay", "৫০০টাকায়", one(500)),
    ("tai-is-unsure", "২০০ টাকা বাকি, ৫০০ টাই দিল", several(200, 500)),
    ("glued-tai-is-unsure", "২০০ টাকা বাকি, ৫০০টাই দিল", NOT_ONE),
    ("glued-takai", "৫০০টাকাই দিল", one(500)),
    ("tii-alone", "৫০০ টিই", NoAmount()),
    ("glued-ta-still-count", "৫০০টা", NoAmount()),
    # "give 500 later" or "500 days later"; the app asks.
    ("glued-din-pore-500", "৫০০দিন পরে", NOT_ONE),
    ("glued-din-pore-500-beside-amount", "২০০ বাকি, ৫০০দিন পরে", NOT_ONE),
    # Beyond a month, দিন পরে may be "give later", so beside an amount it asks.
    ("din-pore-45-beside-amount", "২০০ বাকি, ৪৫ দিন পরে দিবে", several(200, 45)),
    ("mash-pore-uncapped", "৫০০ মাস পরে", NoAmount()),
    # Bare span words stay range-gated.
    ("bare-soptaho-in-range", "২ সপ্তাহ বাকি", NoAmount()),
    ("bare-mash-out-of-range", "২০০ ছিল ৫০০ মাস শেষে দিবে", several(200, 500)),
    ("bangla-may-in-range", "৫মে ৫০০ দিবে", one(500)),
    # An ordinal before a date word is a day of the month.
    ("ordinal-tarikhe", "৫ ই তারিখে দিবে", NoAmount()),
    ("ordinal-month-with-e", "৫ ই ডিসেম্বরে", NoAmount()),
]


# Case endings and Banglish forms, and their neighbours (all once read One).
ROUND_5: list[tuple[str, str, AmountReading | None]] = [
    ("ghontar", "৩ ঘন্টার মধ্যে দিবে", NoAmount()),
    ("ghontay", "২ ঘণ্টায় দিবে", NoAmount()),
    ("miniter", "১০ মিনিটের মধ্যে", NoAmount()),
    ("bochore", "১ বছরে দিবে", NoAmount()),
    ("jonke", "৩ জনকে দিয়েছি", NoAmount()),
    ("bare", "৩ বারে দিবে", NoAmount()),
    ("kistite", "৩ কিস্তিতে দিবে", NoAmount()),
    ("kisti-latin", "3 kisti te dibe", NoAmount()),
    ("sale-latin", "2026 sale", NoAmount()),
    ("saler-latin", "2026 saler", NoAmount()),
    ("diner-latin", "2 diner", NoAmount()),
    ("maser-latin", "2 maser kisti", NoAmount()),
    ("ghontar-latin", "2 ghontar moddhe", NoAmount()),
    ("bar-latin", "3 bar bolsi", NoAmount()),
    ("mase", "৫ মাসে", NoAmount()),
    ("dine", "৩ দিনে দিবে", NoAmount()),
    ("soptahe", "২ সপ্তাহে দিবে", NoAmount()),
    ("tar-latin", "5 tar somoy", NoAmount()),
    ("tay-latin", "5 tay", NoAmount()),
    ("tay-latin-in-bangla", "৫ tay asbe", NoAmount()),
    ("count-blocks-whole", "পুরো ৫ কেজি চাল নিল", NoAmount()),
    ("date-blocks-whole", "সব টাকা ৫ তারিখে দিবে", NoAmount()),
    ("whole-without-number", "sob taka dilo", WholeBalance()),
    ("dine-then-amount-asks", "৩০ দিনে ৫০০", NOT_ONE),
    ("taka-then-mase", "৫০০ টাকা মাসে", one(500)),
    ("mash-then-amount", "২ মাস ৫০০", one(500)),
    ("month-er-then-amount", "১৫ ডিসেম্বরের মধ্যে ৫০০", one(500)),
    # Neighbours found by probing.
    ("tarikher", "৫ তারিখের মধ্যে দিবে", NoAmount()),
    ("tarikher-latin", "5 tarikher moddhe", NoAmount()),
    ("joner-latin", "3 joner", NoAmount()),
    ("minite-latin", "10 minite dibe", NoAmount()),
    ("soptahe-latin", "2 soptahe dibe", NoAmount()),
    ("dine-alone", "৩০ দিনে", NoAmount()),
    ("dine-beyond-a-month", "৪৫ দিনে দিবে", NoAmount()),
    ("soptahe-beyond-range", "৩২ সপ্তাহে", NoAmount()),
    ("soptaho-beyond-range", "৩২ সপ্তাহ", NoAmount()),
    ("may-beyond-range", "৩২ মে", NoAmount()),
    ("mash-beyond-range-alone", "৫০০ মাস শেষে", NoAmount()),
    ("ta-latin", "5 ta dim", NoAmount()),
    ("ta-latin-may-be-taka", "২০০ বাকি, ৫০০ ta", NOT_ONE),
    ("pis-latin", "5 pis", NoAmount()),
    ("kejite", "৫ কেজিতে দিবে", NoAmount()),
    ("kejite-then-price", "৫ কেজিতে ৫০০", one(500)),
    ("tate-clock-or-pieces", "৫ টাতে", NoAmount()),
    ("sale-is-also-english", "২০০ বাকি ৫০০ sale", NOT_ONE),
    ("baki-beside-mase-asks", "২০০ বাকি, ৫০০ মাসে", NOT_ONE),
    # Emphatic -ই keeps the class of its word.
    ("tarikhe-emphatic", "৫ তারিখেই দিবে", NoAmount()),
    ("dine-emphatic", "২ দিনেই দিবে", NoAmount()),
    ("bare-emphatic", "৩ বারেই", NoAmount()),
    ("shale-emphatic", "২০২৬ সালেই", NoAmount()),
    ("ghontate-emphatic", "৩ ঘন্টাতেই", NoAmount()),
    ("kejite-emphatic-then-price", "৫ কেজিতেই ৫০০", one(500)),
    # Spellings, unit case endings, and index and clock words.
    ("tarik-latin", "5 tarik e dibe", NoAmount()),
    ("boshor-latin", "2 boshor", NoAmount()),
    ("saal-latin", "2026 saal", NoAmount()),
    ("dozener", "২ ডজনের দাম", NoAmount()),
    ("litare", "৫ লিটারে", NoAmount()),
    ("pise", "২ পিসে", NoAmount()),
    ("nombor", "৫ নম্বর দোকান", NoAmount()),
    ("nong", "৩ নং কিস্তি", NoAmount()),
    ("spaced-phone-before-nombore", "01712 345678 নম্বরে দিবে", NOT_ONE),
    ("baje-clock", "৫ বাজে আসবে", NoAmount()),
    ("baje-beside-amount-asks", "২০০ বাকি, ৫০০ বাজে খরচ", NOT_ONE),
]


ALL = ROWS + ROUND_5


@pytest.mark.parametrize(("raw", "expected"), [r[1:] for r in ALL], ids=[r[0] for r in ALL])
def test_follower_word_decides_the_number(raw: str, expected: AmountReading | None) -> None:
    reading = read_amount(normalize(raw))
    if expected is NOT_ONE:
        assert not isinstance(reading, One)
    else:
        assert reading == expected


def test_follower_words_are_in_normalized_form() -> None:
    # normalize leaves text in NFC; a word stored any other way would never match.
    every = words.GLUED_FOLLOWERS | words.ORDINAL_ENDINGS | words.AFTER_PERIOD
    assert [w for w in every if unicodedata.normalize("NFC", w) != w] == []

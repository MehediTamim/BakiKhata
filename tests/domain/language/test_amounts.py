import pytest

from bakikhata.domain.language.amounts import (
    AmountReading,
    NoAmount,
    One,
    Several,
    Unclear,
    WholeBalance,
    read_amount,
)
from bakikhata.domain.money import Taka


def one(n: int) -> One:
    return One(Taka(n))


def several(*amounts: int) -> Several:
    return Several(tuple(Taka(n) for n in amounts))


ROWS: list[tuple[str, str, AmountReading]] = [
    # Digits, with and without the taka word or sign (review focus 1).
    ("bangla-sentence-digits", "করিম 500 টাকা বাকি", one(500)),
    ("taka-sign-spaced", "৳ 1500", one(1500)),
    ("taka-before-number", "taka 1500", one(1500)),
    ("taka-glued-after", "1500taka", one(1500)),
    ("tk-glued-after", "500tk", one(500)),
    ("taka-sign-glued", "৳500", one(500)),
    ("whole-decimal-is-allowed", "500.00", one(500)),
    # Bangla number words: units, tens, hundreds, multipliers.
    ("tens-word", "পঁচিশ টাকা", one(25)),
    ("round-tens-word", "চল্লিশ", one(40)),
    ("fused-sho", "পাঁচশো", one(500)),
    ("fused-sh", "পাঁচশ", one(500)),
    ("fused-shoto", "পাঁচশত", one(500)),
    ("fused-variant-spelling", "পাচশো", one(500)),
    ("fused-ek-sh", "একশ", one(100)),
    ("fused-du-sho", "দুশো", one(200)),
    ("digit-then-hajar", "5 হাজার", one(5000)),
    ("bare-hajar", "হাজার টাকা দিলাম", one(1000)),
    ("koti", "এক কোটি", one(10_000_000)),
    ("lakh-and-hajar", "দুই লাখ পঞ্চাশ হাজার", one(250_000)),
    ("hajar-sho-tens", "এক হাজার দুইশো পঞ্চাশ", one(1250)),
    ("hajar-then-digits", "1 হাজার 500", one(1500)),
    # Fractions and fraction prefixes.
    ("der-hajar", "দেড় হাজার", one(1500)),
    ("arai-sho-fused", "আড়াইশো", one(250)),
    ("sare-tin-hajar", "সাড়ে তিন হাজার", one(3500)),
    ("poune-dui-lakh", "পৌনে দুই লাখ", one(175_000)),
    ("shoa-pach-sho", "সোয়া পাঁচশো", one(525)),
    ("shoa-bare-lakh", "সোয়া লাখ", one(125_000)),
    # Banglish and English.
    ("baro-hajar", "baro hajar", one(12_000)),
    ("pach-sho", "pach sho", one(500)),
    ("pach-so-weak-hundred", "pach so", one(500)),
    ("digit-then-so-is-not-hundred", "500 so", one(500)),
    ("der-hajar-latin", "der hajar", one(1500)),
    ("sare-tin-hajar-latin", "sare tin hajar", one(3500)),
    ("english-compound", "twenty five taka", one(25)),
    ("k-suffix", "5k", one(5000)),
    ("decimal-k", "2.5k", one(2500)),
    ("one-lakh", "1 lakh", one(100_000)),
    ("decimal-lakh", "1.5 lakh", one(150_000)),
    # Phone and unit rules.
    ("phone-is-not-amount", "01712345678 নম্বরে 300 taka", one(300)),
    ("kg-count-dropped", "5 kg chal 300 taka", one(300)),
    ("glued-kg-is-not-amount", "5kg chal 300", one(300)),
    ("ta-count-only", "2 টা ডিম", NoAmount()),
    ("word-count-only", "দুই কেজি চাল", NoAmount()),
    ("no-number", "করিম বাকি নিল", NoAmount()),
    ("empty-text", "", NoAmount()),
    ("lone-prefix", "সাড়ে", NoAmount()),
    # Several amounts, in sentence order.
    ("two-amounts", "500 আর 300", several(500, 300)),
    ("correction", "পাঁচশো না পাঁচ হাজার", several(500, 5000)),
    ("bigger-after-hajar-is-new", "1 হাজার 2000", several(1000, 2000)),
    ("same-hundreds-twice", "পাঁচশো পাঁচশো", several(500, 500)),
    ("prefix-after-an-amount", "500 সোয়া লাখ", several(500, 125_000)),
    ("hundred-koti-is-above-the-bound", "একশো কোটি", Unclear("approximate")),
    # Whole balance.
    ("puro-latin", "puro taka dilo", WholeBalance()),
    ("shob-bangla", "সব শোধ করছে", WholeBalance()),
    ("number-beats-puro", "পুরো 500", one(500)),
    # Unclear: approximate, decimal, zero. Never a guess.
    ("prai", "প্রায় 500", Unclear("approximate")),
    ("about", "about 500 taka", Unclear("approximate")),
    ("hajar-pachek", "হাজার পাঁচেক", Unclear("approximate")),
    ("range-hyphen", "500-600", Unclear("approximate")),
    ("range-theke", "500 theke 600", Unclear("approximate")),
    ("range-bangla", "500 থেকে 600 টাকা", Unclear("approximate")),
    ("decimal", "500.50", Unclear("decimal")),
    ("sare-pach-is-decimal", "সাড়ে পাঁচ", Unclear("decimal")),
    ("zero", "0 taka", Unclear("zero")),
    ("zero-word", "শূন্য", Unclear("zero")),
]


@pytest.mark.parametrize(("text", "expected"), [r[1:] for r in ROWS], ids=[r[0] for r in ROWS])
def test_reads_amount(text: str, expected: AmountReading) -> None:
    assert read_amount(text) == expected


# Dates, clock spans and counts have no cap; bare মাস, date, মে and an
# ordinal before a month are range-gated; টার and টায় alone are never an amount.
GATES: list[tuple[str, str, AmountReading]] = [
    ("date-31-is-a-date", "31 তারিখে দিবে", NoAmount()),
    ("date-32-uncapped", "32 তারিখে দিবে", NoAmount()),
    ("month-day-1", "1 ডিসেম্বর", NoAmount()),
    ("month-day-32-uncapped", "32 ডিসেম্বর", NoAmount()),
    ("ordinal-month-in-range", "5 ই মে", NoAmount()),
    ("ordinal-month-out-of-range", "500 ই মে", one(500)),
    ("din-pore-31", "31 দিন পরে", NoAmount()),
    ("din-pore-32-alone-asks", "32 দিন পরে", NoAmount()),
    ("diner-in-range", "3 দিনের", NoAmount()),
    ("hour-0", "0 টায়", NoAmount()),
    ("hour-24", "24 টায়", NoAmount()),
    ("hour-25-alone-asks", "25 টায়", NoAmount()),
    ("ghonta-25-uncapped", "25 ঘন্টা", NoAmount()),
    ("minute-60", "60 মিনিট", NoAmount()),
    ("minute-61-uncapped", "61 মিনিট", NoAmount()),
    ("year-1900", "1900 সালে", NoAmount()),
    ("year-1899-uncapped", "1899 সালে", NoAmount()),
    ("year-2100", "2100 সালের", NoAmount()),
    ("year-2101-uncapped", "2101 সালের", NoAmount()),
    ("people-uncapped", "500 জন", NoAmount()),
    ("times-uncapped", "500 বার", NoAmount()),
    ("pieces-uncapped", "500 খানা", NoAmount()),
    ("kg-uncapped", "500 কেজি", NoAmount()),
    ("years-span-uncapped", "50 বছর", NoAmount()),
    ("short-months-kept", "5 dec", NoAmount()),
    ("may-dropped", "5 may", one(5)),
]


@pytest.mark.parametrize(("text", "expected"), [r[1:] for r in GATES], ids=[r[0] for r in GATES])
def test_follower_class_decides_the_number(text: str, expected: AmountReading) -> None:
    assert read_amount(text) == expected

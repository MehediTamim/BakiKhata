"""Hazard rows: inputs that once read as a wrong single amount.
Each must now read as something the app asks about, never a guessed number."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from bakikhata.domain.language.amounts import (
    AmountReading,
    NoAmount,
    One,
    Several,
    Unclear,
    WholeBalance,
    read_amount,
)
from bakikhata.domain.language.number_words import (
    BANGLA_0_99,
    FRACTION_PREFIXES,
    FRACTIONS,
    LATIN_WORDS,
    MAX_WORDS,
    MULTIPLIERS,
)
from bakikhata.domain.money import Taka


def one(n: int) -> One:
    return One(Taka(n))


def several(*amounts: int) -> Several:
    return Several(tuple(Taka(n) for n in amounts))


NEGATION = Unclear("negation")
NEGATIVE = Unclear("negative")
APPROXIMATE = Unclear("approximate")
MULTIPLY = Unclear("multiply")
TIMES = chr(0xD7)  # the multiplication sign, built here so the source stays ASCII-safe

ROUND_1: list[tuple[str, str, AmountReading]] = [
    # নয় right after a number is "not", never 9.
    ("noy-after-word-run", "পাঁচশো নয়", NEGATION),
    ("noy-after-latin-run", "pach sho noy", NEGATION),
    ("noy-between-amounts", "500 নয় , 600", NEGATION),
    ("noi-after-digits", "500 noi", NEGATION),
    ("noy-after-word-is-not-a-number", "করিমের টাকা বাকি নয়", NoAmount()),
    ("noy-after-name-is-not-a-number", "karim noy", NoAmount()),
    ("noy-before-taka-is-nine", "নয় টাকা", one(9)),
    ("noy-fused-hundred", "নয়শো", one(900)),
    ("noy-before-hajar", "নয় হাজার", one(9000)),
    ("noy-inside-run-before-multiplier", "এক কোটি নয় লাখ", one(1_09_00_000)),
    # A minus glued to a number with nothing before it.
    ("minus-alone", "-500", NEGATIVE),
    ("minus-then-taka", "-500 taka", NEGATIVE),
    ("taka-then-minus", "taka -500", NEGATIVE),
    ("spaced-range-unchanged", "500 - 300", APPROXIMATE),
    # Counters: days, dates, people are not taka.
    ("days", "রহিম 2 দিন পরে দিবে", NoAmount()),
    ("date", "5 তারিখে দিবে", NoAmount()),
    ("people", "3 জন", NoAmount()),
    ("days-then-amount", "2 দিন পরে 500 দিবে", one(500)),
    ("latin-word-days", "karim ek din por dibe", NoAmount()),
    ("latin-month", "2 mash", NoAmount()),
    # Phones and any run of 10 or more digits.
    ("phone-880", "8801712345678", NoAmount()),
    ("phone-plus-880", "+8801712345678", NoAmount()),
    ("phone-no-zero", "1712345678", NoAmount()),
    ("twelve-digits", "017123456789", NoAmount()),
    ("phone-880-then-amount", "8801712345678 300", one(300)),
    ("phone-plus-880-then-amount", "+8801712345678 300", one(300)),
    ("phone-no-zero-then-amount", "1712345678 300", one(300)),
    ("twelve-digits-then-amount", "017123456789 300", one(300)),
    # Above the 99-crore bound, or a doubled multiplier: never an exact amount.
    ("hajar-hajar", "হাজার হাজার টাকা", APPROXIMATE),
    ("shoto-shoto", "শত শত", APPROXIMATE),
    ("koti-koti", "কোটি কোটি", APPROXIMATE),
    ("thousand-koti", "এক হাজার কোটি", APPROXIMATE),
    ("digits-koti", "1000 koti", APPROXIMATE),
    # About words.
    ("moto-bangla", "500 মতো", APPROXIMATE),
    ("mot-bangla", "500 মত", APPROXIMATE),
    ("er-moto", "500 er moto", APPROXIMATE),
    ("mto", "mto 500", APPROXIMATE),
    ("approx", "approx 500", APPROXIMATE),
    ("abt", "abt 500", APPROXIMATE),
    ("around", "around 500", APPROXIMATE),
    ("prai-latin", "prai 500", APPROXIMATE),
    ("praay-latin", "praay 500", APPROXIMATE),
    ("er-kom", "500 এর কম", APPROXIMATE),
    ("er-beshi-latin", "500 er beshi", APPROXIMATE),
    ("er-kom-latin", "500 er kom", APPROXIMATE),
    ("r-beshi", "500 র বেশি", APPROXIMATE),
    ("beshi-without-er-is-not-about", "500 টাকা বেশি", one(500)),
    ("othoba", "500 অথবা 600", APPROXIMATE),
    ("ba", "500 ba 600", APPROXIMATE),
    ("or", "500 or 600", APPROXIMATE),
    # Price notation.
    ("slash-dash", "500/-", one(500)),
    ("slash-equals", "500/= taka", one(500)),
    ("taka-slash-dash", "taka 1500/-", one(1500)),
    # More whole-balance words.
    ("sob-latin", "sob taka dilo", WholeBalance()),
    ("pura-bangla", "পুরা টাকা", WholeBalance()),
]

ROUND_2: list[tuple[str, str, AmountReading]] = [
    # দিন is a day count only before পরে, আগে, ধরে; otherwise it is "give".
    ("din-as-give-after-list", "200 টাকা বাকি , 500 দিন", several(200, 500)),
    ("din-as-give", "500 দিন", one(500)),
    ("din-before-pore", "2 দিন পরে 500 দিবে", one(500)),
    ("din-latin-before-por", "ek din por", NoAmount()),
    ("diner-is-a-count", "3 দিনের বাকি 500", one(500)),
    # /- and /= end a price; they never glue two prices together.
    ("slash-dash-two-prices", "500/-600/-", several(500, 600)),
    ("slash-equals-two-prices", "500/=600", several(500, 600)),
    ("slash-dash-one-two", "1/-2", several(1, 2)),
    ("slash-dash-alone", "500/-", one(500)),
    # Times notation: Unclear("multiply").
    ("times-spaced", f"2 {TIMES} 500", MULTIPLY),
    ("star-spaced", "2 * 500", MULTIPLY),
    ("x-glued-before", "2x 500", MULTIPLY),
    ("x-glued-after", "500 x2", MULTIPLY),
    ("x-glued-both", "2x500", MULTIPLY),
    ("x-glued-trailing", "500x2", MULTIPLY),
    ("x-spaced", "2 x 500", MULTIPLY),
    ("times-glued-raw", f"2{TIMES}500", MULTIPLY),
    ("star-glued-raw", "2*500", MULTIPLY),
    ("pcs-times-price", "5 pcs x 100", MULTIPLY),
    ("xerox-is-a-word", "xerox 500", one(500)),
    # Minus: negative only when glued to the digits.
    ("spaced-dash-is-a-separator", "করিম - 500", one(500)),
    ("glued-minus-after-name", "karim -500 taka", NEGATIVE),
    ("glued-minus-after-number-is-range", "500 -300", APPROXIMATE),
    # Dates: month names, ordinals, years and clock times are not taka.
    ("month-only", "5 ডিসেম্বর দিবে", NoAmount()),
    ("month-then-amount", "5 ডিসেম্বর 500 দিবে", one(500)),
    ("english-month", "5 dec", NoAmount()),
    ("bangla-month", "1 বৈশাখ", NoAmount()),
    ("spaced-ordinal-before-month", "5 ই ডিসেম্বর", NoAmount()),
    ("spaced-clock", "5 টার সময়", NoAmount()),
    ("spaced-year", "2026 সালে", NoAmount()),
    ("months-genitive-count", "2 মাসের 5000", one(5000)),
    # A calendar or clock follower only counts when the number fits it.
    ("tay-means-for", "200 টাকা বাকি , 500 টায় দিলাম", several(200, 500)),
    ("tar-note", "200 বাকি , 500 টার নোট দিল", several(200, 500)),
    ("may-is-a-word", "200 baki , 500 may dibe", several(200, 500)),
    ("bangla-may-out-of-range", "200 ছিল , 500 মে দিবে", several(200, 500)),
    ("jan-is-a-word", "200 baki 500 jan", several(200, 500)),
    ("mar-is-a-word", "200 dilo 500 mar", several(200, 500)),
    ("mash-out-of-range", "200 ছিল 500 মাস শেষে দিবে", several(200, 500)),
    ("date-out-of-range", "200 baki 500 date e dibe", several(200, 500)),
    ("bar-is-an-uncapped-count", "3 বার বলেছি", NoAmount()),
]


@pytest.mark.parametrize(
    ("text", "expected"),
    [r[1:] for r in ROUND_1 + ROUND_2],
    ids=[r[0] for r in ROUND_1 + ROUND_2],
)
def test_reads_hazard_safely(text: str, expected: AmountReading) -> None:
    assert read_amount(text) == expected


_TOKENS = st.one_of(
    st.integers(min_value=0, max_value=10**14).map(str),
    st.sampled_from(sorted({*BANGLA_0_99, *LATIN_WORDS, *MULTIPLIERS, *FRACTIONS})),
    st.sampled_from(sorted(FRACTION_PREFIXES)),
)
# Reaches the bound in a few examples: a big number times a big multiplier.
_BIG = st.tuples(
    st.integers(min_value=100, max_value=10**9).map(str),
    st.sampled_from(["koti", "কোটি", "লাখ", "hajar", "হাজার"]),
).map(list)


@given(st.one_of(_BIG, st.lists(_TOKENS, max_size=8)))
def test_never_reads_one_amount_above_the_bound(tokens: list[str]) -> None:
    reading = read_amount(" ".join(tokens))
    assert not isinstance(reading, One) or reading.amount.value <= MAX_WORDS

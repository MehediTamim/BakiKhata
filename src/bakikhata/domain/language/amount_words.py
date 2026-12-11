"""Words around a number that decide whether it is taka: units, counters, dates, about-words.
Shared by normalize (which glued suffixes to split off) and by the amount reader."""

# Decision 40: a number right before one of these is a count of goods, not taka.
UNIT_WORDS = frozenset({
    "কেজি", "কেজির", "কেজিতে", "গ্রাম", "লিটার", "টা", "টি", "পিস", "ডজন", "প্যাকেট",
    "গ্রামের", "গ্রামে", "লিটারের", "লিটারে", "পিসের", "পিসে", "ডজনের", "ডজনে",
    "প্যাকেটের", "প্যাকেটে",
    "kg", "g", "gram", "liter", "litre", "pcs", "piece", "dozen", "packet",
    "ti", "pis", "keji", "kilo",
})  # fmt: skip
# The word after a number decides what it is, in three classes (fix round 4 ruling).
# Short English forms that are also common words (may, mar, jan) are left out.
_BANGLA_MONTHS = (
    "জানুয়ারি", "জানুয়ারী", "ফেব্রুয়ারি", "ফেব্রুয়ারী", "মার্চ", "এপ্রিল", "জুন",
    "জুলাই", "আগস্ট", "আগষ্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
    "বৈশাখ", "জ্যৈষ্ঠ", "আষাঢ়", "শ্রাবণ", "ভাদ্র", "আশ্বিন", "কার্তিক", "অগ্রহায়ণ", "পৌষ",
    "মাঘ", "ফাল্গুন", "চৈত্র",
)  # fmt: skip
_LATIN_MONTHS = frozenset({
    "january", "february", "march", "april", "june", "july", "august", "september",
    "october", "november", "december",
    "feb", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
})  # fmt: skip
# ডিসেম্বরে, জানুয়ারিতে, ডিসেম্বরের, জানুয়ারির: a month with a case ending is still a month.
_CASE_ENDINGS = ("", "ে", "তে", "র", "ের")
MONTHS = _LATIN_MONTHS | frozenset(m + e for m in _BANGLA_MONTHS for e in _CASE_ENDINGS)
# Spans of time; before one of AFTER_PERIOD ("৫ মাস পরে") they are never taka.
PERIOD_WORDS = frozenset({
    "দিন", "মাস", "সপ্তাহ", "ঘন্টা", "ঘণ্টা", "মিনিট", "বছর",
    "din", "day", "days", "mash", "mas", "month", "months", "soptaho", "week", "weeks",
    "ghonta", "ghanta", "hour", "hours", "minit", "minute", "minutes", "bochor", "year", "years",
})  # fmt: skip
AFTER_PERIOD = frozenset({"পরে", "পর", "আগে", "ধরে", "por", "pore", "age", "dhore"})
# Ruling (fix round 2): দিন alone is the verb "give", so it is a span only before AFTER_PERIOD.
DAY_WORDS = frozenset({"দিন", "din"})


def _with_emphasis(words: frozenset[str]) -> frozenset[str]:
    """তারিখেই, দিনেই, সালেই: a Bangla word with the emphatic -ই keeps its class."""
    return words | frozenset(w + "ই" for w in words if "\u0980" <= w[0] <= "\u09ff")


# টাই, টিই: the counter with emphatic -ই may be taka ("৫০০ টাই" for 500 taka), so it is unsure.
COUNTER_EMPHATIC = frozenset({"টাই", "টিই"})
# A. A number right before one of these is never taka, whatever the number (no cap).
NON_AMOUNT = _with_emphasis(
    UNIT_WORDS
    | MONTHS
    | frozenset({
        "জন", "জনের", "জনকে", "জনে", "বার", "বারে", "বারের", "খানা", "কিস্তি", "কিস্তিতে", "কিস্তির",
        "jon", "joner", "jonke", "jone", "bar", "bare", "person", "people",
        "kisti", "kistite", "kistir",
        "দিনের", "মাসের", "সপ্তাহের", "বছরের", "বছর", "বছরে",
        "diner", "maser", "soptaher", "bochorer", "bochor", "bochore", "year", "years",
        "boshor", "bosor", "bochhor",
        "তারিখ", "তারিখে", "তারিখের", "tarikh", "tarikhe", "tarikher", "tarik", "tarike",
        "সাল", "সালে", "সালের", "sal", "saler", "saal",
        "ঘন্টা", "ঘণ্টা", "ঘন্টার", "ঘণ্টার", "ঘন্টায়", "ঘণ্টায়", "ঘন্টাতে", "ঘণ্টাতে",
        "মিনিট", "মিনিটে", "মিনিটের",
        "ghonta", "ghanta", "ghontar", "ghantar", "ghontay", "ghantay", "hour", "hours",
        "minit", "minite", "miniter", "minute", "minutes",
    })
) - COUNTER_EMPHATIC  # fmt: skip
# B. Never One alone; beside a sure amount they make Several. A clock time or the
# classifier টা + র/য়/তে ("৫০০ টায়" = "for 500"); দিনে ("in 30 days" or "per day", and
# "৩০ দিনে ৫০০" must ask); বাজে (o'clock, or "bad"); sale, which is also an English word;
# নম্বর ("৫ নম্বর দোকান", or the tail of a spaced phone "01712 345678 নম্বরে"); Banglish
# ta, which may be টা or short for taka.
UNSURE = COUNTER_EMPHATIC | _with_emphasis(frozenset({
    "টার", "টায়", "টাতে", "বাজে", "ta", "tar", "tay", "দিনে", "dine", "sale",
    "নম্বর", "নম্বরে", "নম্বরের", "নং", "নাম্বার",
}))  # fmt: skip
# C. A day of the month when 1 to 31; above it the number is unsure (round 5). Bare মাস
# ("৫০০ মাস শেষে"), মাসে, date, মে, bare and locative week words, day(s). An ordinal ending
# before a month or a তারিখ word is a date only when 1 to 31, else an amount ("৫০০ ই দিবে").
DAY_OF_MONTH = (1, 31)
RANGE_GATED = _with_emphasis(frozenset({
    "মাস", "মাসে", "mash", "mas", "mase", "month", "months", "date", "মে",
    "সপ্তাহ", "সপ্তাহে", "soptaho", "soptahe", "week", "weeks", "day", "days",
}))  # fmt: skip
ORDINAL_ENDINGS = frozenset({"ই", "লা", "রা", "ঠা", "শে", "ম"})
DATE_WORDS = MONTHS | frozenset({"মে", "তারিখ", "তারিখে", "tarikh", "tarikhe", "date"})

# Bangla words that may be glued straight to digits and are split off by normalize.
GLUED_FOLLOWERS = (
    frozenset({"টাকা", "টাকার", "টাকায়", "টাকাই", "৳", "র", "এর"})
    | NON_AMOUNT
    | UNSURE
    | RANGE_GATED
    | PERIOD_WORDS
)

WHOLE_WORDS = frozenset({"পুরো", "পুরা", "সব", "puro", "shob", "sob", "full", "all"})
APPROXIMATE_WORDS = frozenset({
    "প্রায়", "মতো", "মত", "about", "around", "moto", "mto", "approx", "abt", "prai", "praay",
})  # fmt: skip
# কম and বেশি mean "about" only after এর: "500 এর কম", "500 er beshi".
OF_WORDS = frozenset({"এর", "er", "র"})
MORE_OR_LESS = frozenset({"কম", "বেশি", "kom", "beshi"})
GLUED_MINUS = "#minus"
# Between two numbers these make a range or a choice: "500 theke 600", "500 ba 600".
RANGE_WORDS = frozenset({"-", GLUED_MINUS, "theke", "থেকে", "অথবা", "ba", "or"})
TIMES_SIGNS = frozenset({"x", chr(0xD7), "*"})

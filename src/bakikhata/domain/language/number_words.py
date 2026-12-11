"""Number words shop owners say or type, in Bangla, Banglish and English.
Shared by the amount reader and by replies (to_words), so rendering and reading round-trip."""

from collections.abc import Mapping
from fractions import Fraction
from types import MappingProxyType

from bakikhata.domain.language.number_words_bn import BANGLA_CANONICAL, BANGLA_VARIANTS

BANGLA_0_99: Mapping[str, int] = MappingProxyType(
    {word: n for n, word in enumerate(BANGLA_CANONICAL)} | BANGLA_VARIANTS
)

_ENGLISH = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
    "nineteen", "twenty",
]  # fmt: skip
_BANGLISH = [
    "shunno", "ek", "dui", "tin", "char", "pach", "choy", "sat", "aat", "noy", "dosh",
    "egaro", "baro", "tero", "choddo", "ponero", "sholo", "shotero", "atharo", "unish", "bish",
]  # fmt: skip
# 60 is left out: "shat" is also how many people type সাত (7).
_LATIN_OTHER = {
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
    "ninety": 90, "panch": 5, "chhoy": 6, "saat": 7, "dos": 10, "ekush": 21, "bais": 22,
    "teish": 23, "chobbish": 24, "pochish": 25, "chabbish": 26, "satash": 27, "atash": 28,
    "untrish": 29, "tirish": 30, "trish": 30, "chollish": 40, "ponchash": 50,
    "sottor": 70, "ashi": 80, "nobboi": 90,
}  # fmt: skip
LATIN_WORDS: Mapping[str, int] = MappingProxyType(
    dict(zip(_ENGLISH, range(21), strict=True))
    | dict(zip(_BANGLISH, range(21), strict=True))
    | _LATIN_OTHER
)

MULTIPLIERS: Mapping[str, int] = MappingProxyType({
    "শ": 100, "শো": 100, "শত": 100, "sho": 100, "hundred": 100,
    "হাজার": 1_000, "hajar": 1_000, "thousand": 1_000,
    "লাখ": 100_000, "লক্ষ": 100_000, "lakh": 100_000,
    "কোটি": 10_000_000, "koti": 10_000_000, "crore": 10_000_000,
})  # fmt: skip
# Loose spellings of "sho": they mean hundred only straight after a Latin number word.
WEAK_HUNDREDS = frozenset({"shoo", "sow", "so"})
FRACTIONS: Mapping[str, Fraction] = MappingProxyType({
    "দেড়": Fraction(3, 2), "আড়াই": Fraction(5, 2), "der": Fraction(3, 2), "arai": Fraction(5, 2),
})  # fmt: skip
# Added to the number that follows: সাড়ে তিন হাজার is (3 + 1/2) x 1,000.
FRACTION_PREFIXES: Mapping[str, Fraction] = MappingProxyType({
    "সাড়ে": Fraction(1, 2), "সোয়া": Fraction(1, 4), "পৌনে": Fraction(-1, 4),
    "sare": Fraction(1, 2), "shoa": Fraction(1, 4), "poune": Fraction(-1, 4),
})  # fmt: skip

MAX_WORDS = 99_99_99_999
_GROUPS = ((10_000_000, "কোটি"), (100_000, "লাখ"), (1_000, "হাজার"))


def to_words(n: int) -> str:
    if not 0 <= n <= MAX_WORDS:
        raise ValueError(f"to_words needs 0 to {MAX_WORDS}, got {n}")
    if n == 0:
        return BANGLA_CANONICAL[0]
    words: list[str] = []
    for size, name in _GROUPS:
        count, n = divmod(n, size)
        if count:
            words.append(f"{BANGLA_CANONICAL[count]} {name}")
    hundreds, n = divmod(n, 100)
    if hundreds:
        words.append(f"{BANGLA_CANONICAL[hundreds]}শো")
    if n:
        words.append(BANGLA_CANONICAL[n])
    return " ".join(words)

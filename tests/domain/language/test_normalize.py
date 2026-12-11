import pytest
from hypothesis import given
from hypothesis import strategies as st

from bakikhata.domain.language.amounts import (
    AmountReading,
    NoAmount,
    One,
    Several,
    Unclear,
    read_amount,
)
from bakikhata.domain.language.normalize import SPELLINGS, normalize
from bakikhata.domain.language.number_words import MAX_WORDS
from bakikhata.domain.money import Taka

_TO_BANGLA = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("করিম ৫০০ টাকা", "করিম 500 টাকা"),
        ("Karim  500 TK", "karim 500 taka"),
        ("১,৫০০ টাকা", "1500 টাকা"),
        ("রহিম\u200b ৩০০", "রহিম 300"),
        ("\u202eকরিম\u202c ২০০", "করিম 200"),
        ("কর\U000e0041িম", "করিম"),
        ("৫ hazar", "5 hajar"),
        ("কত?", "কত ?"),
        ("Tk.1500", "taka 1500"),
    ],
    ids=[
        "bangla-digits",
        "latin-lower-spelling",
        "thousands-sep",
        "zero-width",
        "bidi",
        "tag",
        "spelling-hajar",
        "punct-spaced",
        "tk-glued",
    ],
)
def test_normalizes(raw: str, expected: str) -> None:
    assert normalize(raw) == expected


def test_both_rra_spellings_become_one() -> None:
    assert normalize("বড়") == normalize("বড়") == "বড়"


def test_both_yya_spellings_become_one() -> None:
    assert normalize("য়") == normalize("য়")


def test_spellings_map_to_canonical_forms_only() -> None:
    canonical = set(SPELLINGS.values())
    assert canonical == {"taka", "hajar", "lakh", "koto"}
    assert all(SPELLINGS.get(word, word) == word for word in canonical)


@given(st.text())
def test_is_idempotent(raw: str) -> None:
    assert normalize(normalize(raw)) == normalize(raw)


def test_is_idempotent_when_lowercasing_exposes_a_composition() -> None:
    # Capital W + ring has no precomposed form, but small w + ring does (U+1E98).
    raw = "W̊"
    assert normalize(normalize(raw)) == normalize(raw) == "ẘ"


TIMES = chr(0xD7)  # the multiplication sign, built here so the source stays ASCII-safe

SHAPES: list[tuple[str, str, str]] = [
    ("decimal-k-untouched", "2.5k", "2.5k"),
    ("indian-grouping", "1,50,000", "150000"),
    ("list-comma-kept", "500, 300", "500 , 300"),
    ("taka-sign-spaced", "৳500", "৳ 500"),
    ("spelling-whole-words-only", "hazari bazar", "hazari bazar"),
    ("spelling-koto", "KTO taka?", "koto taka ?"),
    ("spelling-lakh", "5 lac", "5 lakh"),
    ("spelling-tka", "500 tka", "500 taka"),
    ("spelling-takka", "takka", "taka"),
    # Commas, times, glued Bangla followers.
    ("comma-two-two", "20,30 taka", "20 30 taka"),
    ("comma-one-two", "5,10", "5 10"),
    ("comma-two-one", "50,0", "50 0"),
    ("comma-one-four", "1,5000", "1 5000"),
    ("comma-all-two", "10,20,30", "10 20 30"),
    ("comma-after-phone", "01712345678,300", "01712345678 300"),
    ("comma-western-millions", "1,500,000", "1500000"),
    ("times-before-number", "2x500", "2x500"),
    ("times-after-number", "500x2", "500x2"),
    ("exponent-stays-one-token", "1e3", "1e3"),
    ("tk-glued-no-dot", "Tk1500", "taka 1500"),
    ("glued-taka-bangla", "৫০০টাকা", "500 টাকা"),
    ("glued-possessive", "৫০০র", "500 র"),
    ("glued-din", "২দিন", "2 দিন"),
    ("glued-kg-bangla", "৫কেজি", "5 কেজি"),
    ("glued-latin-unchanged", "500tk", "500tk"),
    # Only known followers split; times signs spaced; no leading-zero grouping.
    ("glued-takar", "২০০০টাকার", "2000 টাকার"),
    ("glued-follower-then-digits", "৫০০টাকা৬০০", "500 টাকা 600"),
    ("glued-ordinal-stays", "৫ই", "5ই"),
    ("glued-clock-splits", "৫টার", "5 টার"),
    ("glued-year-splits", "২০২৬সালে", "2026 সালে"),
    ("glued-month-splits", "৫ডিসেম্বর", "5 ডিসেম্বর"),
    ("times-sign-spaced", f"2{TIMES}500", f"2 {TIMES} 500"),
    ("star-spaced", "2*500", "2 * 500"),
    ("x-before-digits-stays", "x500", "x500"),
    ("leading-zero-group", "0,500", "0 500"),
]


@pytest.mark.parametrize(("raw", "expected"), [r[1:] for r in SHAPES], ids=[r[0] for r in SHAPES])
def test_normalizes_shapes(raw: str, expected: str) -> None:
    assert normalize(raw) == expected


def several(*amounts: int) -> Several:
    return Several(tuple(Taka(n) for n in amounts))


NOT_ONE = None  # marks rows where anything but a single amount is safe

RAW: list[tuple[str, str, AmountReading | None]] = [
    ("comma-two-two", "20,30 taka", several(20, 30)),
    ("comma-one-two", "5,10", several(5, 10)),
    ("comma-two-one", "50,0", Unclear("zero")),
    ("comma-one-four", "1,5000", several(1, 5000)),
    ("comma-thousands", "1,500", One(Taka(1500))),
    ("comma-indian-lakh", "1,50,000", One(Taka(150_000))),
    ("comma-bangla-digits", "১,৫০০", One(Taka(1500))),
    ("comma-space-is-a-list", "500, 300", several(500, 300)),
    ("comma-leading-zero", "0,500", NOT_ONE),
    ("noy-correction", "৫০০ নয়, ৬০০", Unclear("negation")),
    ("phone-bangla-880", "৮৮০১৭১২৩৪৫৬৭৮", NoAmount()),
    ("phone-bangla-880-then-amount", "৮৮০১৭১২৩৪৫৬৭৮ ৩০০", One(Taka(300))),
    ("tk-grouped-slash-dash", "Tk 1,500/-", One(Taka(1500))),
    ("bangla-slash-dash", "৫০০/-", One(Taka(500))),
    ("bangla-slash-dash-two-prices", "৫০০/-৬০০", several(500, 600)),
    ("glued-taka", "৫০০টাকা", One(Taka(500))),
    ("glued-takar", "২০০০টাকার", One(Taka(2000))),
    ("glued-possessive-moto", "৫০০র মতো", Unclear("approximate")),
    ("glued-kg-then-price", "৫কেজি চাল ৩০০", One(Taka(300))),
    ("glued-din-pore", "২দিন পরে", NoAmount()),
    ("glued-takar-then-din", "১০টাকার ডিম ৫০০ দিন", several(10, 500)),
    ("glued-follower-then-digits", "৫০০টাকা৬০০", several(500, 600)),
    ("glued-ordinal", "৫ই", NOT_ONE),
    ("glued-ordinal-in-sentence", "করিম ৫ই ডিসেম্বর দিবে", NOT_ONE),
    ("glued-ordinal-tarikh", "৫ই তারিখে দিবে", NOT_ONE),
    ("glued-ordinal-la", "১লা বৈশাখ দিবে", NOT_ONE),
    ("glued-ordinal-she", "২১শে ফেব্রুয়ারি", NOT_ONE),
    ("glued-ordinal-m", "৫ম", NOT_ONE),
    ("glued-clock", "৫টার সময় আসবে", NOT_ONE),
    ("glued-clock-tay", "৩টায় দিবে", NOT_ONE),
    ("glued-khana", "২খানা রুটি", NOT_ONE),
    ("glued-joner", "২জনের", NOT_ONE),
    ("glued-bar", "৩বার বলেছি", NOT_ONE),
    ("glued-year", "২০২৬সালে", NOT_ONE),
    ("glued-tay-means-for", "২০০ টাকা বাকি, ৫০০টায় দিলাম", several(200, 500)),
    ("glued-tay-alone-asks", "চাল ৫০০টায় দিলাম", NoAmount()),
    ("glued-takay", "৫০০টাকায়", One(Taka(500))),
    ("glued-may-in-range", "৫মে ৫০০ দিবে", One(Taka(500))),
    ("times-glued-before", f"2{TIMES} 500", Unclear("multiply")),
    ("times-glued-after", f"500{TIMES} 2", Unclear("multiply")),
    ("times-glued-right", f"2 {TIMES}500", Unclear("multiply")),
    ("star-glued-before", "2* 500", Unclear("multiply")),
    ("star-glued-right", "500 *2", Unclear("multiply")),
    ("x-glued-before", "2x 500", Unclear("multiply")),
    ("x-glued-right", "500 x2", Unclear("multiply")),
    ("x-glued-both", "2x500", Unclear("multiply")),
    ("x-glued-trailing", "500x2", Unclear("multiply")),
    ("x-spaced", "2 x 500", Unclear("multiply")),
    ("tk-dot-unchanged", "tk.1500", One(Taka(1500))),
    ("tk-glued-unchanged", "Tk1500", One(Taka(1500))),
    ("xerox-unaffected", "xerox 500", One(Taka(500))),
]


@pytest.mark.parametrize(("raw", "expected"), [r[1:] for r in RAW], ids=[r[0] for r in RAW])
def test_raw_text_reads_safely(raw: str, expected: AmountReading | None) -> None:
    reading = read_amount(normalize(raw))
    if expected is NOT_ONE:
        assert not isinstance(reading, One)
    else:
        assert reading == expected


@given(st.integers(min_value=1, max_value=MAX_WORDS))
def test_digit_text_round_trips(n: int) -> None:
    for raw in (str(n), f"{n:,}", f"{n} taka", f"{n:,} টাকা", str(n).translate(_TO_BANGLA)):
        assert read_amount(normalize(raw)) == One(Taka(n)), raw

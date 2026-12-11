import pytest

from bakikhata.domain.language import direction
from bakikhata.domain.language.direction import (
    Direction,
    DirectionReading,
    Strength,
    read_direction,
)
from bakikhata.domain.language.normalize import normalize

C, P = Direction.CREDIT, Direction.PAYMENT
VERB, NOUN = Strength.VERB, Strength.NOUN

# Rows are train.jsonl sentences, except ids starting "probe-" (brief examples and edge probes).
# The id names the rule each row pins.
ROWS: list[tuple[str, str, Direction | None, Strength | None]] = [
    # Third-person "took" means the customer took goods on credit.
    ("take-3p-bangla", "করিম ভাই ৫০০ টাকার বাকি নিল", C, VERB),
    ("take-3p-bangla-perfect", "শফিক দুই কেজি ডাল নিয়েছে কেজি একশো বিশ টাকা বাকিতে", C, VERB),
    ("take-3p-banglish", "karim 3 kg chini nise, kg 130 taka, baki", C, VERB),
    ("take-away-phrase", "কে যেন এসে হাজার টাকা বাকি নিয়ে গেল", C, VERB),
    ("dhar-take-compound", "নাসির চাচা আজকে দেড় হাজার টাকার মাল ধার নিয়েছে", C, VERB),
    # First-person "gave" said by the shop means credit.
    ("give-1p-banglish", "rahim ke 300 taka baki dilam, chal dal nise", C, VERB),
    ("give-1p-bangla", "আমি করিমকে 500 টাকা দিলাম", C, VERB),
    ("give-1p-bangla-perfect", "আমি নাসিরকে দেড়শো টাকা দিয়েছি", C, VERB),
    ("give-1p-banglish-no-noun", "ami nasir ke choy sho taka dilam", C, VERB),
    ("baki-give-imperative", "করিমকে সাড়ে চার হাজার টাকা বাকি দাও", C, VERB),
    ("baki-give-1p-is-credit", "rahim ke baki dilam 600 taka", C, VERB),
    # Third-person "gave" means the customer paid.
    ("give-3p-bangla", "ফাতেমা টাকা দিয়েছে", P, VERB),
    ("give-3p-banglish", "rahim 200 taka dilo", P, VERB),
    ("give-away-phrase", "নাসির চাচা এসে দেড় হাজার টাকা দিয়ে গেছে", P, VERB),
    ("give-3p-honorific", "হাজী সাহেব শফিক 500 টাকা দিয়েছেন", P, VERB),
    ("joma-give-compound", "সুমন 300 টাকা জমা দিল", P, VERB),
    ("joma-take-1p-compound", "দুইশো টাকা জমা নিলাম", P, VERB),
    ("receive-1p-bangla", "হাসানের কাছ থেকে 1000 টাকা পেলাম", P, VERB),
    ("receive-1p-banglish", "ajke 200 taka pelam", P, VERB),
    ("shodh-verb", "করিম ভাই ৫০০ টাকা শোধ করল", P, VERB),
    ("mitiye-verb-beats-baki-noun", "হাসান সব বাকি মিটিয়ে দিয়েছে", P, VERB),
    ("ferot-verb", "jobeda apa 400 taka ferot dise", P, VERB),
    ("banglish-pay-verb", "karim 1k pay korse", P, VERB),
    ("give-3p-verb-beats-baki-noun", "hasan sare tinsho taka dilo, baki theke kata jabe", P, VERB),
    # English verbs.
    ("english-settled-beats-baki", "Hasan settled 2500 of his baki", P, VERB),
    ("english-paid", "Fatema paid 1000 today", P, VERB),
    ("english-gave-me", "nasir gave me 750 cash against his dues", P, VERB),
    ("english-received", "received 1000 taka payment.", P, VERB),
    ("english-took", "Fatema took goods worth 1200 on credit", C, VERB),
    ("english-owes", "nasir owes me 600 more from today's purchase", C, VERB),
    ("english-i-gave", "i gave hasan four hundred taka.", C, VERB),
    ("english-lent", "i lent shofiq five hundred taka", C, VERB),
    # Nouns are weak evidence, used only when no verb is found.
    ("probe-noun-baki-bangla", "করিম ৫০০ বাকি", C, NOUN),
    ("noun-baki-write", "সুমনের নামে 500 টাকা বাকি লেখো", C, NOUN),
    ("noun-joma", "সুমন জমা 300", P, NOUN),
    ("noun-english-credit", "add 450 taka credit.", C, NOUN),
    ("probe-noun-english-payment", "record seven hundred taka payment from anowar", P, NOUN),
    ("noun-both-is-ambiguous", "sumon er khate 750 joma koro baki hisebe", None, None),
    # A negated verb makes the result ambiguous.
    ("probe-negated-ni-suffix-give", "রহিম আজ টাকা দেয়নি", None, None),
    ("negated-ni-suffix-take", "ফাতেমা 300 টাকা নেয়নি", None, None),
    ("negated-ni-suffix-honorific", "জবা আপা দুইশো টাকা নেননি", None, None),
    ("negated-banglish-nai", "nasir ke 400 taka dei nai", None, None),
    ("negated-banglish-nai-beats-baki", "jobeda apa taka dey nai, 450 baki thaklo", None, None),
    ("negated-english-did-not", "sumon did not pay the 200 taka.", None, None),
    ("negated-english-never", "i never gave anowar 300 taka", None, None),
    (
        "negated-english-didnt-beats-took",
        "jobeda didn't pay cash, took 900 worth on baki",
        None,
        None,
    ),
    ("probe-negated-noy-after-noun", "রহিমের ৫০০ বাকি নয়", None, None),
    # Nothing directional.
    ("probe-nothing-name-amount", "karim 500", None, None),
    ("nothing-write-only", "মিনা আপার খাতায় লেখো", None, None),
    # Glued words are not split here; asking is the safe outcome.
    ("glued-words-ask", "শফিক450 টাকাবাকিনিয়েগেল", None, None),
]


@pytest.mark.parametrize(
    ("raw", "direction", "strength"),
    [row[1:] for row in ROWS],
    ids=[row[0] for row in ROWS],
)
def test_reads_direction_from_train_sentences(
    raw: str, direction: Direction | None, strength: Strength | None
) -> None:
    reading = read_direction(normalize(raw))

    assert (reading.direction, reading.strength) == (direction, strength)


def test_settled_is_a_payment_verb_with_its_evidence() -> None:
    reading = read_direction(normalize("Hasan settled 2500 of his baki"))

    assert reading == DirectionReading(P, VERB, ("settled",))


def test_baki_dilam_compound_is_the_evidence() -> None:
    reading = read_direction(normalize("rahim ke 300 taka baki dilam"))

    assert reading == DirectionReading(C, VERB, ("baki dilam",))


def test_noun_reading_names_the_noun() -> None:
    reading = read_direction(normalize("করিম ৫০০ বাকি"))

    assert reading == DirectionReading(C, NOUN, ("বাকি",))


def test_no_direction_word_gives_no_evidence() -> None:
    assert read_direction(normalize("karim 500")) == DirectionReading(None, None, ())


def test_negation_is_the_evidence_for_an_ambiguous_reading() -> None:
    reading = read_direction(normalize("hasan 700 taka dey nai"))

    assert reading == DirectionReading(None, None, ("nai",))


def test_verbs_of_both_directions_are_ambiguous_and_name_both() -> None:
    reading = read_direction("karim 500 taka nilo ar 200 taka dilo")

    assert reading == DirectionReading(None, None, ("nilo", "dilo"))


def test_noy_after_a_number_is_left_to_the_amount_reader() -> None:
    reading = read_direction(normalize("৫০০ নয় ৬০০ টাকা বাকি"))

    assert reading == DirectionReading(C, NOUN, ("বাকি",))


def test_curly_apostrophe_negation_counts() -> None:
    reading = read_direction(normalize("jobeda didn\N{RIGHT SINGLE QUOTATION MARK}t pay"))

    assert reading == DirectionReading(None, None, ("didn't",))


def test_chini_is_sugar_not_a_negation() -> None:
    reading = read_direction("karim 2 kg chini nise")

    assert reading.direction is C


def test_empty_text_has_no_direction() -> None:
    assert read_direction("") == DirectionReading(None, None, ())


def test_repeated_negation_is_named_once() -> None:
    reading = read_direction("rahim dilo na , na")

    assert reading == DirectionReading(None, None, ("na",))


@pytest.mark.parametrize("table", ["_VERBS", "_PHRASES", "_NOUNS"])
def test_word_tables_are_read_only(table: str) -> None:
    with pytest.raises(TypeError):
        getattr(direction, table)["paid"] = C


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[baki] 500", DirectionReading(C, NOUN, ("baki",))),
        ("rahim 500 -dilo-", DirectionReading(P, VERB, ("dilo",))),
        ("rahim /paid/ 500", DirectionReading(P, VERB, ("paid",))),
    ],
    ids=["probe-square-brackets", "probe-hyphens", "probe-slashes"],
)
def test_brackets_hyphens_and_slashes_are_trimmed(text: str, expected: DirectionReading) -> None:
    assert read_direction(text) == expected


@pytest.mark.parametrize(
    "text", ["rahim 500 due date", "rahim credit card 500"], ids=["due-date", "credit-card"]
)
def test_due_date_and_credit_card_are_not_direction_nouns(text: str) -> None:
    assert read_direction(text) == DirectionReading(None, None, ())

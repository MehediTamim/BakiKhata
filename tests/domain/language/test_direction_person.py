import pytest

from bakikhata.domain.language.direction import (
    Direction,
    DirectionReading,
    Strength,
    read_direction,
)
from bakikhata.domain.language.normalize import normalize

C, P = Direction.CREDIT, Direction.PAYMENT
VERB, NOUN = Strength.VERB, Strength.NOUN

# Who gave to whom. Rows are review probes unless the id ends in "-train".
# A decisive reading must never be wrong, so an unclear person or recipient asks.
ROWS: list[tuple[str, str, Direction | None, Strength | None]] = [
    # Noun + verb pair: only the person combinations train supports are decisive.
    ("pair-baki-gave-3p-asks", "রহিম ৫০০ টাকা বাকি দিল", None, None),
    ("pair-baki-gave-3p-banglish-asks", "rahim er baki dilo", None, None),
    ("pair-baki-dise-asks", "rahim baki dise", None, None),
    ("pair-baki-gave-away-asks", "রহিম বাকি দিয়ে গেছে", None, None),
    ("pair-joma-took-3p-asks", "রহিম জমা নিল", None, None),
    ("pair-baki-gave-1p", "বাকি দিলাম", C, VERB),
    ("pair-baki-gave-1p-train", "hasan ke ek hajar taka baki dilam", C, VERB),
    ("pair-baki-took-away-train", "কে যেন এসে হাজার টাকা বাকি নিয়ে গেল", C, VERB),
    ("pair-joma-gave-3p", "জমা দিল", P, VERB),
    ("pair-joma-gave-away", "রহিম জমা দিয়ে গেছে", P, VERB),
    ("pair-joma-took-1p-train", "দুইশো টাকা জমা নিলাম", P, VERB),
    # English verbs right after a first-person subject: the shop is the subject, so ask.
    ("english-i-took-asks", "i took 500 from rahim", None, None),
    ("english-we-took-asks", "we took 500 from rahim", None, None),
    ("english-i-bought-asks", "i bought 500 worth from rahim", None, None),
    ("english-i-borrowed-asks", "i borrowed 500 from rahim", None, None),
    ("english-i-paid-asks", "i paid rahim 500", None, None),
    ("english-i-repaid-asks", "i repaid rahim 500", None, None),
    ("english-i-returned-asks", "i returned 500 to rahim", None, None),
    ("english-ami-paid-asks", "ami paid rahim 500", None, None),
    ("english-owe-you-asks", "i owe you 500", None, None),
    ("english-lent-me-asks", "rahim lent me 500", None, None),
    ("english-i-lent-train", "i lent shofiq five hundred taka", C, VERB),
    ("english-i-gave-train", "i gave hasan four hundred taka.", C, VERB),
    ("english-owes-me-train", "nasir owes me 600 more from today's purchase", C, VERB),
    # Bare "gave" names no direction on purpose: "rahim gave 500" could be either.
    ("english-bare-gave-asks", "rahim gave 500", None, None),
    # A recipient (-কে, -রে, ke, re) with a third-person "gave": someone gave to the customer.
    ("recipient-ke-dilo-asks", "rahim ke 500 dilo", None, None),
    ("recipient-ke-dise-asks", "rahim ke 500 dise", None, None),
    ("recipient-ke-first-asks", "রহিমকে ছেলে ৫০০ টাকা দিল", None, None),
    ("recipient-ke-second-asks", "ছেলে রহিমকে ৫০০ টাকা দিল", None, None),
    ("recipient-re-banglish-asks", "rahim re 500 dilo", None, None),
    ("recipient-re-bangla-asks", "রহিমরে ৫০০ দিছে", None, None),
    ("recipient-pronoun-asks", "তাকে ৫০০ দিল", None, None),
    ("recipient-gave-away-asks", "ছেলে রহিমকে ৫০০ টাকা দিয়ে গেছে", None, None),
    ("not-recipient-ajke", "রহিম আজকে ৫০০ দিল", P, VERB),
    ("not-recipient-amake", "আমাকে রহিম ৫০০ দিল", P, VERB),
    ("not-recipient-kore-train", "মিনা আপা পাঁচশো টাকা পরিশোধ করে দিল", P, VERB),
    ("not-recipient-ajke-train", "sumon bhai ajke 600 taka clear korlo", P, VERB),
    ("recipient-with-1p-gave-train", "আমি করিমকে 500 টাকা দিলাম", C, VERB),
    # The same rules at the sentence level, not only on adjacent words.
    ("anywhere-i-have-paid-asks", "i have paid rahim 500", None, None),
    ("anywhere-ive-paid-asks", "i've paid rahim 500", None, None),
    ("anywhere-weve-paid-asks", "we've paid rahim 500", None, None),
    ("anywhere-i-already-paid-asks", "i already paid rahim 500", None, None),
    ("anywhere-i-comma-paid-asks", "i, paid rahim 500", None, None),
    ("anywhere-i-just-took-asks", "i just took 500 from rahim", None, None),
    ("anywhere-i-also-bought-asks", "i also bought 500 from rahim", None, None),
    ("anywhere-bangla-3p-verb-decides", "ami jani rahim 500 dilo", P, VERB),
    ("anywhere-bangla-3p-verb-decides-bn", "আমি দেখলাম রহিম ৫০০ দিল", P, VERB),
    ("recipient-pay-korlam-asks", "rahim ke 500 pay korlam", None, None),
    ("recipient-pay-korse-asks", "rahim ke 500 pay korse", None, None),
    ("recipient-porishodh-asks", "রহিমকে ৫০০ টাকা পরিশোধ করলাম", None, None),
    ("recipient-ferot-bangla-asks", "রহিমকে ৫০০ ফেরত", None, None),
    ("recipient-ferot-banglish-asks", "rahim ke 500 ferot", None, None),
    ("recipient-got-1p-from-train", "হাসানের কাছ থেকে 1000 টাকা পেলাম", P, VERB),
    ("recipient-got-1p-from-2-train", "আনোয়ারের কাছ থেকে 500 টাকা পেলাম", P, VERB),
    ("source-took-3p-asks", "ছেলে রহিমের কাছ থেকে ৫০০ টাকা নিল", None, None),
    ("source-took-3p-banglish-asks", "chele rahim er kach theke 500 nilo", None, None),
    ("source-from-me-took-3p", "রহিম আমার কাছ থেকে ৫০০ টাকা বাকি নিল", C, VERB),
    ("no-subject-paid-to-asks", "paid 500 to rahim", None, None),
    ("no-subject-returned-to-asks", "returned 500 to rahim", None, None),
    ("no-subject-took-from-asks", "took 500 from rahim", None, None),
    ("no-subject-owes-from-train", "nasir owes me 600 more from today's purchase", C, VERB),
    # A first-person ending with a settle root: the shop paid someone, so ask.
    ("own-settle-porishodh-korlam-asks", "৫০০ টাকা পরিশোধ করলাম", None, None),
    ("own-settle-pay-korlam-asks", "500 taka pay korlam", None, None),
    ("own-settle-joma-korlam-asks", "৫০০ টাকা জমা করলাম", None, None),
    ("own-settle-ferot-dilam-asks", "500 ferot dilam", None, None),
    ("own-settle-shodh-korechi-asks", "500 taka shodh korechi", None, None),
    ("own-got-pelam-stays", "৫০০ টাকা পেলাম", P, VERB),
    ("own-baki-dilam-stays", "বাকি দিলাম", C, VERB),
    ("own-joma-dil-3p-stays", "জমা দিল", P, VERB),
    ("own-joma-nilam-received-train", "দুইশো টাকা জমা নিলাম", P, VERB),
    # A bare থেকে/theke is a source too, wherever কাছ sits.
    ("source-bare-theke-bn-asks", "রহিমের থেকে ৫০০ নিল", None, None),
    ("source-bare-theke-asks", "rahim er theke 500 nilo", None, None),
    ("source-bare-theke-no-er-asks", "chele rahim theke 500 nilo", None, None),
    ("source-kache-theke-asks", "ছেলে রহিমের কাছে থেকে ৫০০ নিল", None, None),
    ("probe-source-theika-bn-asks", "রহিমের থেইকা ৫০০ নিছে", None, None),
    ("probe-source-theika-asks", "rahim theika 500 nise", None, None),
    ("probe-source-took-away-asks", "ছেলে রহিমের থেকে ৫০০ নিয়ে গেছে", None, None),
    ("probe-source-from-me-stays", "রহিম আমার থেকে ৫০০ বাকি নিল", C, VERB),
    ("probe-source-got-from-stays", "rahim theke 500 pelam", P, VERB),
    ("source-baki-theke-train", "hasan sare tinsho taka dilo, baki theke kata jabe", P, VERB),
    # First-person endings -সি, -চি, -লুম, -lum.
    ("own-ending-si-asks", "৫০০ টাকা ফেরত দিসি", None, None),
    ("own-ending-korsi-asks", "পরিশোধ করসি", None, None),
    ("own-ending-lum-bn-asks", "৫০০ টাকা শোধ করলুম", None, None),
    ("own-ending-lum-asks", "500 taka shodh korlum", None, None),
    ("probe-own-ending-chi-asks", "৫০০ টাকা শোধ করচি", None, None),
    ("probe-got-pelum-stays", "৫০০ টাকা পেলুম", P, VERB),
    # First-person future, and a first-person pronoun with a settle root.
    ("own-future-deb-asks", "আমি ৫০০ টাকা ফেরত দেব", None, None),
    ("own-future-korbo-asks", "500 taka pay korbo", None, None),
    ("own-future-dibo-asks", "ami rahim er 500 shodh kore dibo", None, None),
    ("own-future-dib-asks", "আমি রহিমের ৫০০ শোধ করে দিব", None, None),
    ("probe-own-future-debo-asks", "আমি ৫০০ টাকা ফেরত দেবো", None, None),
    ("probe-own-future-dibo-bn-asks", "৫০০ টাকা ফেরত দিবো", None, None),
    ("probe-own-future-dimu-bn-asks", "৫০০ টাকা ফেরত দিমু", None, None),
    ("probe-own-future-kormu-asks", "500 taka pay kormu", None, None),
    ("probe-own-future-dimu-asks", "500 ferot dimu", None, None),
    ("probe-own-future-amra-korbo-asks", "আমরা ৫০০ টাকা শোধ করব", None, None),
    ("probe-own-future-korum-asks", "500 taka shodh korum", None, None),
    ("probe-own-future-korum-bn-asks", "৫০০ টাকা শোধ করুম", None, None),
    ("probe-own-future-joma-korbo-asks", "500 joma korbo", None, None),
    ("probe-own-future-joma-neb-asks", "৫০০ টাকা জমা নেব", None, None),
    ("probe-english-i-will-pay-asks", "i will pay rahim 500", None, None),
    ("probe-english-ill-pay-asks", "i'll pay rahim 500", None, None),
    ("probe-own-clear-korlam-asks", "500 taka clear korlam", None, None),
    ("probe-sob-is-not-future-train", "জবেদা সব বাকি শোধ করেছে", P, VERB),
    ("probe-sob-shodh-train", "ছোট রহিম তিনশো টাকা দিয়ে সব শোধ", P, VERB),
    ("probe-ami-pelam-stays", "আমি ৫০০ টাকা পেলাম", P, VERB),
    # More negation words.
    ("negation-nothing", "rahim paid nothing", None, None),
    ("negation-no", "no payment from rahim", None, None),
    ("negation-nah", "rahim dilo nah", None, None),
    ("negation-nah-bangla", "রহিম দিল নাহ", None, None),
    ("negation-none", "rahim paid none", None, None),
]


@pytest.mark.parametrize(
    ("raw", "direction", "strength"),
    [row[1:] for row in ROWS],
    ids=[row[0] for row in ROWS],
)
def test_person_and_recipient_decide_or_ask(
    raw: str, direction: Direction | None, strength: Strength | None
) -> None:
    reading = read_direction(normalize(raw))

    assert (reading.direction, reading.strength) == (direction, strength)


def test_wrong_person_pair_names_the_pair() -> None:
    assert read_direction("rahim baki dise") == DirectionReading(None, None, ("baki dise",))


def test_first_person_english_names_subject_and_verb() -> None:
    assert read_direction("i paid rahim 500") == DirectionReading(None, None, ("i", "paid"))


def test_recipient_names_the_marker_and_the_verb() -> None:
    reading = read_direction("rahim ke 500 dilo")

    assert reading == DirectionReading(None, None, ("ke", "dilo"))

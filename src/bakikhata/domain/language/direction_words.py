"""Word tables for reading direction, written from train.jsonl and the pilot only.
Bangla entries are NFC-normalized on load, because normalize decomposes য় and ড়."""

import unicodedata
from collections.abc import Iterable, Mapping
from types import MappingProxyType

from bakikhata.domain.language.number_runs import NEGATION_WORDS


def _nfc(words: Iterable[str]) -> frozenset[str]:
    return frozenset(unicodedata.normalize("NFC", word) for word in words)


# The customer took goods: third-person "took", in any tense.
TOOK_3P = _nfc({
    "নিল", "নিলো", "নিলেন", "নিয়েছে", "নিয়েছেন", "নিছে", "নিসে", "নিয়েছিল", "নিয়েছিলো",
    "nilo", "nil", "nise", "nisse", "nilen", "niyeche", "niyese", "nichhe", "nicche",
})  # fmt: skip
# Said by the shop, "I gave" can only mean goods or cash went out on credit (decision 39).
GAVE_1P = _nfc({
    "দিলাম", "দিয়েছি", "দিছি", "দিসি", "দিয়েছিলাম", "দিলুম",
    "dilam", "diyechi", "disi", "dichi", "diyesi", "diyechilam", "dilum",
})  # fmt: skip
# The customer gave: money came in.
GAVE_3P = _nfc({
    "দিল", "দিলো", "দিলেন", "দিয়েছে", "দিয়েছেন", "দিছে", "দিসে", "দিয়েছিল", "দিয়েছিলো",
    "dilo", "dil", "dilen", "dise", "disey", "diyeche", "diyese", "diyechen", "dichhe",
    "dicche", "diyechilo", "disilo",
})  # fmt: skip
GOT_1P = _nfc({
    "পেলাম", "পেলুম", "পেয়েছি", "পাইছি", "পাইসি", "পাইলাম",
    "pelam", "pelum", "peyechi", "paisi", "paichi", "pailam",
})  # fmt: skip
SETTLE_ROOTS = _nfc({
    "শোধ", "পরিশোধ", "মিটিয়ে", "মিটিয়েছে", "মিটাল", "মেটাল", "ফেরত",
    "shodh", "shod", "sodh", "porishodh", "mitiye", "ferot", "ferat", "clear", "pay",
})  # fmt: skip

ENGLISH_CREDIT = frozenset({"took", "owes", "bought", "borrowed", "lent"})
ENGLISH_PAYMENT = frozenset({"paid", "repaid", "settled", "cleared", "received", "returned"})
CREDIT_VERBS = TOOK_3P | GAVE_1P | ENGLISH_CREDIT
PAYMENT_VERBS = GAVE_3P | GOT_1P | SETTLE_ROOTS | ENGLISH_PAYMENT
# "i have paid rahim" or "we just took from rahim": with the shop anywhere as the subject,
# an English verb flips or means something else. "i lent" stays credit: the shop lends.
# Bangla verbs carry their person in the ending, so this applies to English verbs only.
FIRST_PERSON = _nfc({
    "i", "we", "i've", "we've", "i'd", "i'm", "i'll", "we'll", "ami", "amra", "আমি", "আমরা",
})  # fmt: skip
PERSON_SENSITIVE = (ENGLISH_CREDIT | ENGLISH_PAYMENT) - {"lent"}
# With no subject, "paid 500 to rahim" or "took 500 from rahim" is the shop acting.
ENGLISH_MARKED: Mapping[str, frozenset[str]] = MappingProxyType({
    "to": frozenset({"paid", "repaid", "returned"}),
    "from": frozenset({"took", "bought", "borrowed"}),
})  # fmt: skip

# Two-word verbs whose halves alone are not directional ("দিয়ে" is also "with").
CREDIT_PHRASES = _nfc({
    "নিয়ে গেল", "নিয়ে গেলো", "নিয়ে গেছে", "নিয়ে গেলেন", "niye gelo", "niye gese", "niye geche",
    "i gave", "i've given",
})  # fmt: skip
# Third-person "gave away": the same person rule as GAVE_3P applies to these.
GAVE_AWAY = _nfc({
    "দিয়ে গেল", "দিয়ে গেলো", "দিয়ে গেছে", "দিয়ে গেলেন", "diye gelo", "diye gese", "diye geche",
})  # fmt: skip
PAYMENT_PHRASES = GAVE_AWAY | {"gave me", "gave back", "paid back", "given me"}
# The customer is the one owed or lending here; the shop's ledger has no word for that.
UNCLEAR_PHRASES = frozenset({"lent me", "owe you"})

# A direction noun joined to a give or take form is decisive only in the persons train
# shows: "বাকি দিলাম", "বাকি নিল", "জমা দিল", "জমা নিলাম". "বাকি দিল" (who gave?) asks.
CREDIT_PAIR_VERBS = (
    GAVE_1P | TOOK_3P | _nfc({"দাও", "দেন", "নিয়ে", "dao", "den", "niye"})
)  # fmt: skip
PAYMENT_PAIR_VERBS = GAVE_3P | _nfc({"নিলাম", "নিয়েছি", "দিয়ে", "nilam", "niyechi", "diye"})
GIVE_OR_TAKE = CREDIT_PAIR_VERBS | PAYMENT_PAIR_VERBS

# A recipient with a payment verb means money went to the customer: "রহিমকে দিল",
# "rahim ke pay korlam". Only first-person "got" (পেলাম) names the shop as receiver.
RECIPIENT_WORDS = frozenset({"ke", "re"})
RECIPIENT_SUFFIXES = ("কে", "রে")
# Same endings, not a recipient: time words, "to me", "okay", করে/পরে ("having done",
# "later") and থেকে ("from").
NOT_RECIPIENTS = _nfc({
    "আজকে", "কালকে", "আমাকে", "আমারে", "ওকে", "করে", "পরে", "থেকে",
    "amake", "amare", "ok", "oke",
})  # fmt: skip
# "রহিমের (কাছ) থেকে নিল": someone took from the customer, so it is not credit. "আমার
# (কাছ) থেকে নিল" (took from me) is the plain credit case; কাছ is skipped to find the owner.
SOURCE_MARKERS = _nfc({"থেকে", "থেইকা", "থাইকা", "theke", "theika", "thaika", "theka"})
SOURCE_NEAR = _nfc({"কাছ", "কাছে", "kach", "kache"})
OWN_SOURCE = _nfc({"আমার", "amar"})
SOURCE_TAKES = TOOK_3P | _nfc({"নিয়ে", "niye"})
# "পরিশোধ করলাম", "pay korbo", "আমি ফেরত দেব": the shop paying, past or future. First-person
# "got" or "took" (পেলাম, জমা নিলাম) is the shop receiving, so it stays payment.
OWN_SETTLE_ROOTS = SETTLE_ROOTS | _nfc({"জমা", "joma", "jama"})
FIRST_PERSON_ENDINGS = (
    "লাম", "লেম", "ুম", "েছি", "ছি", "সি", "চি", "বো", "মু",
    "lam", "lem", "um", "chi", "si", "bo", "mu",
)  # fmt: skip
# Future forms with a bare ব ending are listed, because a ব suffix would also match সব.
FIRST_PERSON_FUTURE = _nfc({"দেব", "দিব", "করব", "নেব", "নিব"})
RECEIVED_1P = GOT_1P | _nfc({"নিলাম", "নিলুম", "নিয়েছি", "nilam", "nilum", "niyechi"})

CREDIT_NOUNS = _nfc({
    "বাকি", "বাকিতে", "বাকির", "ধার", "ধারে",
    "baki", "bakki", "bakite", "bakir", "dhar", "dhare", "credit", "due", "dues",
})  # fmt: skip
PAYMENT_NOUNS = _nfc({"জমা", "joma", "jama", "payment"})
# "due date" and "credit card" are not about a khata.
NOUN_BLOCKERS = frozenset({"date", "card"})

# Sentences are short, so a negation anywhere in one makes the whole reading ambiguous.
NEGATIONS = _nfc({
    "না", "নাই", "নেই", "নি", "na", "nai", "nei", "ni",
    "not", "never", "didn't", "didnt", "hasn't", "hasnt", "haven't", "havent",
    "doesn't", "doesnt", "don't", "dont", "won't", "wont", "no", "nothing", "none", "nah", "নাহ",
})  # fmt: skip
# The -নি suffix glued to a verb stem; listed by stem because চিনি (sugar) also ends in নি.
_BANGLA_STEMS = ("দেয়", "দেন", "দিই", "দেই", "নেয়", "নেন", "নিই", "করে", "করেন", "পায়", "পাই")
_LATIN_STEMS = ("dey", "dei", "de", "dai", "dy", "dew", "ney", "nei", "ne", "kore", "kor", "pay")
NEGATED_FORMS = _nfc(
    [stem + tail for stem in _BANGLA_STEMS for tail in ("নি", "নাই")]
    + [stem + tail for stem in _LATIN_STEMS for tail in ("ni", "nai")]
)
# নয় negates only right after a direction word; after a number the amount reader owns it.
NOY = _nfc(NEGATION_WORDS)

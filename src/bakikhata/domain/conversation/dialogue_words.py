"""The fixed yes and no words of the read-back, in normalized form.
The whole reply must be one of them; "হ্যাঁ, তবে ৬০০" is not a yes."""

from bakikhata.domain.language.normalize import normalize

YES_WORDS = frozenset(
    normalize(word)
    for word in (
        *("হ্যাঁ", "হ্যা", "হা", "জি", "জ্বি", "ঠিক আছে"),
        *("yes", "ji", "ok", "okay", "thik ache", "hae"),
    )
)
NO_WORDS = frozenset(normalize(word) for word in ("না", "no", "na", "nah"))
_TRAILING = " ।.!?"


def is_reply_word(text: str) -> bool:
    """True when the whole reply is one yes or no word."""
    return normalize(text).rstrip(_TRAILING) in YES_WORDS | NO_WORDS

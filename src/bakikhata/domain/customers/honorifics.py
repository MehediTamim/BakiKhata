"""Honorific words that are dropped before matching a name, and the folding used for forms.
Folding is normalize itself, so a stored name and a spoken one reach the same shape."""

from bakikhata.domain.language.normalize import normalize

HONORIFICS = frozenset({"ভাই", "সাহেব", "মিয়া", "চাচা", "মামা", "আপা", "ভাবী", "খালা", "bhai", "saheb", "apa"})


def fold(text: str) -> str:
    return normalize(text)


def strip_honorifics(text: str) -> str:
    """Drop honorific words, matched as whole tokens only."""
    return " ".join(token for token in fold(text).split() if token not in HONORIFICS)

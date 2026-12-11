"""Reads the category a shopkeeper names for a new customer: regular, new or blocked.
"New" counts only next to a category word, because "নতুন খদ্দের" only says the customer is new."""

import re

from bakikhata.domain.khata.policy import Category
from bakikhata.domain.language.normalize import normalize

_CATEGORY = "(?:category|catagory|ক্যাটাগরি|ক্যাটেগরি)"
_NEW = "(?:new|notun|নতুন)"
_NEW_CATEGORY = re.compile(f"{_NEW}[\\s\\-]*{_CATEGORY}|{_CATEGORY}\\S*[\\s,:\\-]*{_NEW}(?![a-z])")
_REGULAR_PREFIXES = tuple(map(normalize, ("নিয়মিত", "regular", "niyomito", "niyomit")))
_BLOCKED_PREFIXES = tuple(map(normalize, ("ব্লক", "block")))
_NEW_WORDS = frozenset(map(normalize, ("নতুন", "new", "notun")))
_TRAILING = " ।.!?"


def read_category(text: str) -> Category | None:
    """None when no category is named or the text names more than one."""
    normalized = normalize(text)
    tokens = normalized.split()
    if any(t.startswith(_BLOCKED_PREFIXES) for t in tokens):
        return Category.BLOCKED
    regular = any(t.startswith(_REGULAR_PREFIXES) for t in tokens)
    new = _NEW_CATEGORY.search(normalized) is not None
    if regular == new:
        return None
    return Category.REGULAR if regular else Category.NEW


def read_category_reply(text: str) -> Category | None:
    """The answer to "which category?": a bare "নতুন" is enough here."""
    if normalize(text).strip().rstrip(_TRAILING).strip() in _NEW_WORDS:
        return Category.NEW
    return read_category(text)

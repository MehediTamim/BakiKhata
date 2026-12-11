"""Text check at the API edge: blank and over-long messages stop here.
Normalizing stays in the domain."""

import unicodedata
from typing import Literal

EdgeReason = Literal["text_empty", "text_too_long"]


class EdgeRejected(Exception):  # noqa: N818 - name fixed by the plan
    def __init__(self, reason: EdgeReason) -> None:
        super().__init__(reason)
        self.reason: EdgeReason = reason


def clean_text(raw: str, max_chars: int) -> str:
    text = raw.strip()
    if not any(unicodedata.category(ch)[0] in "LN" for ch in text):
        raise EdgeRejected("text_empty")
    if len(text) > max_chars:
        raise EdgeRejected("text_too_long")
    return text

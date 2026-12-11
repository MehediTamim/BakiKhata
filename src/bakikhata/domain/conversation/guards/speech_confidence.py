"""Voice with low or unknown confidence starts the read-back with "আপনি কি বললেন...?".
An unmeasured threshold or confidence counts as not sure."""

from typing import Literal


def needs_did_you_say(
    source: Literal["text", "voice"], confidence: float | None, threshold: float | None
) -> bool:
    if source != "voice":
        return False
    return threshold is None or confidence is None or confidence < threshold

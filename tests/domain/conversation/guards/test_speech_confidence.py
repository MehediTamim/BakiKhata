"""Voice with low or unknown confidence starts the read-back with "did you say"."""

import pytest

from bakikhata.domain.conversation.guards.speech_confidence import needs_did_you_say


@pytest.mark.parametrize(
    ("source", "confidence", "threshold", "expected"),
    [
        ("voice", 0.9, None, True),
        ("text", 0.1, 0.8, False),
        ("voice", 0.9, 0.8, False),
        ("voice", 0.5, 0.8, True),
        ("voice", None, 0.8, True),
        ("voice", 0.8, 0.8, False),
    ],
    ids=["no-threshold", "text", "above", "below", "no-confidence", "at-threshold"],
)
def test_needs_did_you_say(
    source: str, confidence: float | None, threshold: float | None, expected: bool
) -> None:
    assert needs_did_you_say(source, confidence, threshold) is expected  # type: ignore[arg-type]

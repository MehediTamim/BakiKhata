"""The Tier enum names only the readers that exist."""

from bakikhata.domain.khata.entry import Tier


def test_tier_has_exactly_rules_and_llm() -> None:
    assert {t.value for t in Tier} == {"rules", "llm"}

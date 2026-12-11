"""The pattern table's own contracts: every example, unique ids, directions, size."""

import pytest

from bakikhata.application.intent.rule_patterns import PATTERNS, RESERVED, Pattern
from bakikhata.application.intent.rules import RulesAnswer, read_by_rules
from bakikhata.domain.conversation.intent import ENTRY_INTENTS
from bakikhata.domain.language.normalize import normalize

_EXAMPLES = [(p, e) for p in PATTERNS for e in p.examples]


@pytest.mark.parametrize(("pattern", "example"), _EXAMPLES, ids=[e for _, e in _EXAMPLES])
def test_every_example_is_answered_by_its_own_pattern(pattern: Pattern, example: str) -> None:
    answer = read_by_rules(normalize(example))

    assert isinstance(answer, RulesAnswer)
    assert answer.pattern == pattern.id


def test_pattern_ids_are_unique_and_entry_patterns_have_a_direction() -> None:
    ids = [p.id for p in PATTERNS]

    assert len(ids) == len(set(ids))
    assert all((p.direction is not None) == (p.intent in ENTRY_INTENTS) for p in PATTERNS)


def test_reserved_holds_time_question_and_verb_words() -> None:
    assert {"আজ", "কাল", "কত", "কি", "নিল", "dilo", "baki", "আমি"} <= RESERVED


def test_pattern_count_is_between_15_and_25() -> None:
    assert 15 <= len(PATTERNS) <= 25

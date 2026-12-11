"""Scope guard: only the intent `other` is declined."""

import pytest

from bakikhata.domain.conversation.guards.result import Decline, Pass
from bakikhata.domain.conversation.guards.scope import check_scope
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import read


def test_scope_declines_other_only() -> None:
    assert check_scope(read("আজ বৃষ্টি হবে?", Intent.OTHER)) == Decline()


@pytest.mark.parametrize(
    "intent", [i for i in Intent if i is not Intent.OTHER], ids=lambda i: i.value
)
def test_scope_passes_every_other_intent(intent: Intent) -> None:
    assert check_scope(read("করিম ৫০০", intent)) == Pass()

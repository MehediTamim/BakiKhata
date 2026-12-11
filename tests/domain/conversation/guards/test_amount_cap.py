import pytest

from bakikhata.domain.conversation.guards.amount_cap import check_cap
from bakikhata.domain.conversation.guards.result import OverCap, Pass, Refuse
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import Settings
from tests.domain.conversation.guards.entry_builders import check_for


@pytest.mark.parametrize("kind", [EntryKind.CREDIT, EntryKind.PAYMENT])
def test_cap_refuses_above_20000_only(kind: EntryKind) -> None:
    assert check_cap(check_for(kind, 20_001), Settings()) == Refuse(
        OverCap(Taka(20_001), Taka(20_000))
    )
    assert check_cap(check_for(kind, 20_000), Settings()) == Pass()

import pytest

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.overpayment import check_overpayment
from bakikhata.domain.conversation.guards.result import Confirm, Pass
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.settings import Settings
from tests.domain.conversation.guards.entry_builders import check_for


@pytest.mark.parametrize(
    ("kind", "amount", "outstanding", "confirms"),
    [
        (EntryKind.PAYMENT, 1_000, 800, True),
        (EntryKind.PAYMENT, 800, 800, False),
        (EntryKind.PAYMENT, 100, -200, True),
        (EntryKind.CREDIT, 5_000, 800, False),
    ],
    ids=["over", "exact", "into-advance", "credit-never"],
)
def test_overpayment_confirms_above_balance(
    kind: EntryKind, amount: int, outstanding: int, confirms: bool
) -> None:
    result = check_overpayment(check_for(kind, amount, outstanding=outstanding), Settings())
    assert result == (Confirm(AskField.CONFIRM_OVERPAYMENT) if confirms else Pass())

"""What a guard says about a draft: pass, decline, ask, confirm or refuse.
Expected outcomes are values, never exceptions."""

from dataclasses import dataclass

from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.customers.customer import Customer
from bakikhata.domain.khata.policy import Blocked, OverLimit
from bakikhata.domain.money import Taka

_CONFIRMATIONS = frozenset(
    {AskField.CONFIRM_DATE, AskField.CONFIRM_DUPLICATE, AskField.CONFIRM_OVERPAYMENT}
)


@dataclass(frozen=True, slots=True)
class Pass:
    pass


@dataclass(frozen=True, slots=True)
class Decline:
    pass


@dataclass(frozen=True, slots=True)
class AskFor:
    field: AskField
    choices: tuple[Customer, ...] = ()


@dataclass(frozen=True, slots=True)
class Confirm:
    field: AskField

    def __post_init__(self) -> None:
        if self.field not in _CONFIRMATIONS:
            raise ValueError(f"not a confirmation field: {self.field}")


@dataclass(frozen=True, slots=True)
class OverCap:
    amount: Taka
    cap: Taka


@dataclass(frozen=True, slots=True)
class Refuse:
    reason: OverCap | OverLimit | Blocked


GuardResult = Pass | Decline | AskFor | Confirm | Refuse

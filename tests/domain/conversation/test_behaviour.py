from bakikhata.domain.conversation.behaviour import (
    Behaviour,
    behaviour_of,
    confirmations,
    decide,
    describe,
)
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.result import (
    AskFor,
    Confirm,
    Decline,
    OverCap,
    Pass,
    Refuse,
)
from bakikhata.domain.khata.policy import Blocked, OverLimit
from bakikhata.domain.money import Taka

DATE = Confirm(AskField.CONFIRM_DATE)
DUP = Confirm(AskField.CONFIRM_DUPLICATE)
REFUSE = Refuse(Blocked())


def test_decide_order() -> None:
    assert decide([AskFor(AskField.AMOUNT), REFUSE]) == REFUSE
    assert decide([DATE, REFUSE]) == REFUSE
    assert decide([REFUSE, Decline()]) == Decline()
    assert decide([Pass(), DATE, AskFor(AskField.AMOUNT)]) == AskFor(AskField.AMOUNT)


def test_decide_takes_the_first_of_a_class() -> None:
    assert decide([DATE, DUP]) == DATE
    assert decide([AskFor(AskField.CUSTOMER), AskFor(AskField.AMOUNT)]) == AskFor(AskField.CUSTOMER)


def test_decide_of_nothing_passes() -> None:
    assert decide(()) == Pass()


def test_confirmations_lists_every_confirm_in_order() -> None:
    assert confirmations([DUP, Pass(), DATE]) == (AskField.CONFIRM_DUPLICATE, AskField.CONFIRM_DATE)
    assert confirmations([Pass(), REFUSE]) == ()


def test_behaviour_of_each_result() -> None:
    assert behaviour_of(Pass()) is Behaviour.DO
    assert behaviour_of(AskFor(AskField.AMOUNT)) is Behaviour.ASK
    assert behaviour_of(DATE) is Behaviour.ASK
    assert behaviour_of(Decline()) is Behaviour.DECLINE
    assert behaviour_of(REFUSE) is Behaviour.REFUSE


def test_describe_names_the_result_for_the_trace() -> None:
    cap = Refuse(OverCap(Taka(2), Taka(1)))
    limit = Refuse(OverLimit(Taka(1), Taka(1), Taka(1)))
    assert [describe(r) for r in (Pass(), Decline(), AskFor(AskField.AMOUNT), DATE)] == [
        "pass",
        "decline",
        "ask:amount",
        "confirm:confirm_date",
    ]
    assert [describe(r) for r in (cap, limit, REFUSE)] == [
        "refuse:over_cap",
        "refuse:over_limit",
        "refuse:blocked",
    ]

"""Run 1, the LLM alone, and the helpers every run shares."""

import pytest

from bakikhata.application.session import Label
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.money import Taka
from bakikhata.interface.ablation.baseline import (
    ASK_INTENT,
    Prediction,
    exact_customer,
    plain_number,
    run1,
)
from tests.fakes.intent_model import said

C01 = CustomerId("c01")
C02 = CustomerId("c02")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("৫০০", 500),
        ("1,200", 1200),
        ("৫০০ টাকা", 500),
        ("পাঁচশো", None),
        ("", None),
        ("0", None),
        ("2.5k", 2),
    ],
)
def test_plain_number(text: str, expected: int | None) -> None:
    assert plain_number(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("করিম", C01),
        ("Karim", C01),
        ("karim", C01),
        ("করিমের", None),
        ("রহিম", None),
        ("Boro Rahim", C02),
        ("বড় রহিম", C02),
        ("করিম ভাই", None),
        ("", None),
    ],
)
def test_exact_customer(book: CustomerBook, text: str, expected: CustomerId | None) -> None:
    assert exact_customer(text, book) == expected


def test_ask_intent_is_the_failure_answer() -> None:
    assert Prediction(Behaviour.ASK, Label(ask_for=AskField.INTENT)) == ASK_INTENT


@pytest.mark.parametrize(
    ("proposal", "behaviour", "label"),
    [
        (said(Intent.OTHER), Behaviour.DECLINE, {"intent": Intent.OTHER}),
        (said(Intent.UNCLEAR), Behaviour.ASK, {"ask_for": AskField.INTENT}),
        (
            said(Intent.ADD_CREDIT, "Karim", "500"),
            Behaviour.DO,
            {"intent": Intent.ADD_CREDIT, "amount": Taka(500), "customer": C01},
        ),
        (
            said(Intent.BALANCE, "Karim", ""),
            Behaviour.DO,
            {"intent": Intent.BALANCE, "customer": C01},
        ),
        (
            said(Intent.ADD_CUSTOMER, "তানিয়া", ""),
            Behaviour.DO,
            {"intent": Intent.ADD_CUSTOMER, "new_customer_name": "তানিয়া"},
        ),
        (said(Intent.LIST_DUES, "Karim", ""), Behaviour.DO, {"intent": Intent.LIST_DUES}),
    ],
)
def test_run1(
    book: CustomerBook, proposal: IntentProposal, behaviour: Behaviour, label: dict[str, object]
) -> None:
    assert run1(proposal, book) == Prediction(behaviour, Label(**label))  # type: ignore[arg-type]

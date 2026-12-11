"""Run 1 of the ablation, the model alone, and the pieces runs 2 to 4 build on.
Run 1 parses the model's quoted text on purpose: it is the baseline the design asks for."""

import re
from dataclasses import dataclass
from typing import Final

from bakikhata.application.session import Label
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.customers.customer import Customer, CustomerId
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka

AMOUNT_INTENTS: Final = frozenset({Intent.ADD_CREDIT, Intent.ADD_PAYMENT, Intent.CORRECT_LAST})
NO_CUSTOMER_INTENTS: Final = frozenset(
    {Intent.LIST_DUES, Intent.DAILY_SUMMARY, Intent.ADD_CUSTOMER}
)
_DIGITS = re.compile(r"\d+")
_BANGLA_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


@dataclass(frozen=True, slots=True)
class Prediction:
    behaviour: Behaviour
    label: Label


ASK_INTENT: Final = Prediction(Behaviour.ASK, Label(ask_for=AskField.INTENT))


def plain_number(amount_text: str) -> int | None:
    digits = _DIGITS.search(amount_text.translate(_BANGLA_TO_ASCII).replace(",", ""))
    value = int(digits.group()) if digits else 0
    return value or None


def _forms(customer: Customer) -> set[str]:
    raw = (customer.name.value, *customer.spellings, customer.nickname or "")
    return {form for form in map(normalize, raw) if form}


def exact_customer(customer_text: str, book: CustomerBook) -> CustomerId | None:
    wanted = normalize(customer_text)
    owners = [c.id for c in book.customers if wanted and wanted in _forms(c)]
    return owners[0] if len(owners) == 1 else None


def terminal(proposal: IntentProposal) -> Prediction | None:
    """OTHER and UNCLEAR end every run the same way."""
    if proposal.intent is Intent.OTHER:
        return Prediction(Behaviour.DECLINE, Label(intent=Intent.OTHER))
    if proposal.intent is Intent.UNCLEAR:
        return ASK_INTENT
    return None


def do_prediction(
    proposal: IntentProposal, amount: int | None, customer: CustomerId | None
) -> Prediction:
    """A DO with the fields a label of this intent can hold."""
    intent = proposal.intent
    name = proposal.customer_text.strip() if intent is Intent.ADD_CUSTOMER else None
    label = Label(
        intent=intent,
        customer=None if intent in NO_CUSTOMER_INTENTS else customer,
        amount=Taka(amount) if amount and intent in AMOUNT_INTENTS else None,
        new_customer_name=name or None,
    )
    return Prediction(Behaviour.DO, label)


def run1(proposal: IntentProposal, book: CustomerBook) -> Prediction:
    return terminal(proposal) or do_prediction(
        proposal, plain_number(proposal.amount_text), exact_customer(proposal.customer_text, book)
    )

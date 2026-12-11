"""Runs 2 to 4 of the ablation: the model's reply plus one more component each.
These are the plan's reading of "plus component X", not production code paths."""

from bakikhata.application.session import Label
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.customer_pick import (
    NewName,
    PickContext,
    Picked,
    pick_customer,
)
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.guards.direction_agreement import entry_kind
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.conversation.intent import (
    ENTRY_INTENTS,
    REVERSAL_INTENTS,
    Intent,
    IntentProposal,
)
from bakikhata.domain.conversation.reading import Reading
from bakikhata.domain.customers.customer_book import Ambiguous, CustomerBook, Found
from bakikhata.domain.khata.entry import EntryKind
from bakikhata.domain.language.amounts import One
from bakikhata.domain.language.direction import read_direction
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka
from bakikhata.interface.ablation.baseline import (
    Prediction,
    do_prediction,
    exact_customer,
    terminal,
)

_PICKS_EXISTING = frozenset({Intent.BALANCE, Intent.REMINDER_DRAFT})
_MODEL_DIRECTION = {Intent.ADD_CREDIT: "credit", Intent.ADD_PAYMENT: "payment"}


def _amount(reading: Reading) -> int | None:
    return reading.amount.amount.value if isinstance(reading.amount, One) else None


def _ask(field: AskField, intent: Intent | None = None, **fields: object) -> Prediction:
    return Prediction(Behaviour.ASK, Label(intent=intent, ask_for=field, **fields))  # type: ignore[arg-type]


def run2(proposal: IntentProposal, reading: Reading, book: CustomerBook) -> Prediction:
    return terminal(proposal) or do_prediction(
        proposal, _amount(reading), exact_customer(proposal.customer_text, book)
    )


def run3(proposal: IntentProposal, reading: Reading, book: CustomerBook) -> Prediction:
    base = run2(proposal, reading, book)
    if proposal.intent in ENTRY_INTENTS and entry_kind(reading) is None:
        return _ask(AskField.DIRECTION, customer=base.label.customer)
    return base


def run4(proposal: IntentProposal, reading: Reading, context: PickContext) -> Prediction:
    intent = proposal.intent
    if (done := terminal(proposal)) is not None:
        return done
    if intent in ENTRY_INTENTS:
        return _entry(proposal, reading, context)
    if intent in _PICKS_EXISTING:
        return _existing(proposal, reading, context)
    if intent in REVERSAL_INTENTS:
        return _reversal(proposal, reading, context.book)
    return run3(proposal, reading, context.book)


def _entry(proposal: IntentProposal, reading: Reading, context: PickContext) -> Prediction:
    kind = entry_kind(reading)
    intent = proposal.intent if kind is not None else None
    amount = _amount(reading) if kind is not None else None
    picked = pick_customer(reading.text, proposal.customer_text, context, offer_new=True)
    if isinstance(picked, AskFor):
        return _ask(picked.field, intent, amount=_taka(amount))
    if isinstance(picked, NewName):
        return _ask(AskField.NEW_CUSTOMER, intent, amount=_taka(amount))
    return _done(proposal, picked, kind, amount)


def _done(
    proposal: IntentProposal, picked: Picked, kind: EntryKind | None, amount: int | None
) -> Prediction:
    if kind is None:
        return _ask(AskField.DIRECTION, customer=picked.customer.id)
    return do_prediction(proposal, amount, picked.customer.id)


def _taka(amount: int | None) -> Taka | None:
    return Taka(amount) if amount else None


def _existing(proposal: IntentProposal, reading: Reading, context: PickContext) -> Prediction:
    picked = pick_customer(reading.text, proposal.customer_text, context, offer_new=False)
    if isinstance(picked, AskFor):
        return _ask(picked.field, proposal.intent)
    if isinstance(picked, Picked):
        return do_prediction(proposal, None, picked.customer.id)
    return _ask(AskField.CUSTOMER, proposal.intent)


def _reversal(proposal: IntentProposal, reading: Reading, book: CustomerBook) -> Prediction:
    found = book.scan(reading.text)
    amount = _amount(reading)
    if isinstance(found, Ambiguous):
        return _ask(AskField.WHICH_CUSTOMER, proposal.intent, amount=_taka(amount))
    return do_prediction(proposal, amount, found.customer.id if isinstance(found, Found) else None)


def direction_policies(model_intent: Intent | None, text: str) -> dict[str, str | None]:
    model = _MODEL_DIRECTION.get(model_intent) if model_intent else None
    found = read_direction(normalize(text)).direction
    lexicon = found.value if found else None
    return {
        "llm_only": model,
        "lexicon_only": lexicon,
        "agree_or_ask": model if model is not None and model == lexicon else None,
        "lexicon_else_llm": lexicon or model,
    }

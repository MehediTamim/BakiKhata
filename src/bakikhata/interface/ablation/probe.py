"""The probe: what the model alone says about a sentence, and what runs 1 to 4 make of it.
The model call is `read_llm` from the router probe: one copy of FIRST, then one RETRY."""

from typing import Literal

from bakikhata.application.ports import IntentModel, TraceValue
from bakikhata.application.reply_trace import label_fields
from bakikhata.domain.conversation.customer_pick import PickContext
from bakikhata.domain.conversation.intent import IntentProposal
from bakikhata.domain.conversation.reading import read
from bakikhata.interface.ablation.ablated import direction_policies, run2, run3, run4
from bakikhata.interface.ablation.baseline import ASK_INTENT, Prediction, run1
from bakikhata.interface.router_eval.probe import read_llm

Outcome = IntentProposal | Literal["invalid", "timeout"]


def model_outcome(model: IntentModel, text: str) -> tuple[Outcome, str]:
    proposal, label = read_llm(model, text)
    if proposal is not None:
        return proposal, label
    return ("timeout" if label == "timeout" else "invalid"), label


def _predictions(proposal: IntentProposal, text: str, context: PickContext) -> list[Prediction]:
    reading = read(text, proposal.intent)
    book = context.book
    return [
        run1(proposal, book),
        run2(proposal, reading, book),
        run3(proposal, reading, book),
        run4(proposal, reading, context),
    ]


def probe_fields(outcome: Outcome, text: str, context: PickContext) -> dict[str, TraceValue]:
    """`text` is the normalized sentence the model was given."""
    proposal = outcome if isinstance(outcome, IntentProposal) else None
    predictions = [ASK_INTENT] * 4 if proposal is None else _predictions(proposal, text, context)
    fields: dict[str, TraceValue] = {}
    for n, prediction in enumerate(predictions, start=1):
        fields |= label_fields(prediction.behaviour, prediction.label, f"r{n}.")
    policies = direction_policies(proposal.intent if proposal else None, text)
    return fields | {f"dir.{name}": value for name, value in policies.items()}

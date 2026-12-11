"""The trace fields of a reply: its label, why and waiting state, never the message or the text.
Eval strings are used throughout, so a trace compares directly with a case's expectation."""

from collections.abc import Mapping
from typing import Final

from bakikhata.application.ports import TraceValue
from bakikhata.application.session import Label, Reply
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue_states import AwaitingField, AwaitingYesNo

# One name per concept: a per-call timeout is "llm_timeout"; "wall" is the per-request budget.
BUDGET_NAMES: Final[Mapping[str, str]] = {
    "llm_calls": "llm_calls",
    "retries": "retries",
    "wall": "wall",
    "timeout": "llm_timeout",
}


def label_fields(behaviour: Behaviour, label: Label, prefix: str = "") -> dict[str, TraceValue]:
    return {
        f"{prefix}behaviour": behaviour.value,
        f"{prefix}intent": label.intent.value if label.intent else None,
        f"{prefix}amount": label.amount.value if label.amount is not None else None,
        f"{prefix}customer": label.customer,
        f"{prefix}ask_for": label.ask_for.value if label.ask_for else None,
        f"{prefix}new_customer_name": label.new_customer_name,
    }


def reply_fields(reply: Reply) -> dict[str, TraceValue]:
    why = reply.why
    return label_fields(reply.behaviour, reply.label) | {
        "tier": why.tier.value if why.tier else None,
        "guards": ",".join(why.guards),
        "customer_source": why.customer_source,
        "model_failure": why.model_failure,
        "budget_exceeded": BUDGET_NAMES.get(why.model_failure or ""),
        "direction": why.direction,
        "amount_kind": why.amount_kind,
        "wrote": why.wrote,
        "answering": why.answering,
        "awaiting": awaiting_of(reply),
        "notice": reply.notice is not None,
    }


def awaiting_of(reply: Reply) -> str | None:
    state = reply.session.dialogue
    if isinstance(state, AwaitingYesNo):
        return "yes_no"
    return "field" if isinstance(state, AwaitingField) else None

"""The traced facts of one turn, parsed once from a trace record's fields and spans.
Every field may be missing (old trace lines), so each reads as None, False or empty."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from bakikhata.application.ports import SpanRecord, TraceValue
from bakikhata.domain.conversation.behaviour import Behaviour

RULES_SPAN = "router.rules"
LLM_SPAN = "llm.intent"
_BEHAVIOURS = frozenset(b.value for b in Behaviour)


@dataclass(frozen=True, slots=True)
class Facts:
    route: str
    outcome: str | None
    tier: str | None
    guards: tuple[str, ...]
    customer_source: str | None
    model_failure: str | None
    intent: str | None
    direction: str | None
    amount: str | None
    awaiting: str | None
    wrote: bool
    answering: bool
    rules: SpanRecord | None
    llm: tuple[SpanRecord, ...]

    @property
    def is_error(self) -> bool:
        return self.outcome is not None and self.outcome not in _BEHAVIOURS

    @property
    def is_voice(self) -> bool:
        return self.route == "voice"


def facts_of(fields: Mapping[str, TraceValue], spans: Sequence[SpanRecord], route: str) -> Facts:
    guards = _text(fields.get("guards")) or ""
    return Facts(
        route=route,
        outcome=_text(fields.get("outcome")),
        tier=_text(fields.get("tier")),
        guards=tuple(g for g in guards.split(",") if g),
        customer_source=_text(fields.get("customer_source")),
        model_failure=_text(fields.get("model_failure")),
        intent=_text(fields.get("intent")),
        direction=_text(fields.get("direction")),
        amount=_text(fields.get("amount_kind")),
        awaiting=_text(fields.get("awaiting")),
        wrote=fields.get("wrote") is True,
        answering=fields.get("answering") is True,
        rules=next((s for s in spans if s.name == RULES_SPAN), None),
        llm=tuple(s for s in spans if s.name == LLM_SPAN),
    )


def _text(value: TraceValue) -> str | None:
    return value if isinstance(value, str) and value else None

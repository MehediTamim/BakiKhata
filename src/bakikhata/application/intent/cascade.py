"""The cascade: rules first, then the wrapped LLM. A rules answer never calls the model.
Model errors pass through unchanged so the caller can ask; a RETRY skips the rules."""

from bakikhata.application.intent.rules import Abstained, RulesAnswer, read_by_rules
from bakikhata.application.ports import Attempt, IntentModel, Tracer
from bakikhata.domain.conversation.intent import IntentProposal


class Cascade:
    def __init__(self, llm: IntentModel, tracer: Tracer) -> None:
        self._llm = llm
        self._tracer = tracer

    def read_intent(self, text: str, attempt: Attempt) -> IntentProposal:
        if attempt is Attempt.FIRST:
            answer = self._read_rules(text)
            if answer is not None:
                return answer
        return self._llm.read_intent(text, attempt)

    def _read_rules(self, text: str) -> IntentProposal | None:
        with self._tracer.span("router.rules") as span:
            result = read_by_rules(text)
            if isinstance(result, RulesAnswer):
                span.note(outcome="answered", pattern=result.pattern, reason=None)
                return result.proposal
            span.note(outcome="abstained", pattern=_ids(result), reason=result.reason)
            return None


def _ids(result: Abstained) -> str | None:
    return ",".join(result.patterns) or None

"""An IntentModel wrapper that stops calling a model that is down.

Every outcome of the inner call settles the breaker, so a half-open probe never stays stuck."""

from collections.abc import Callable

from bakikhata.application.errors import ModelReplyInvalid, ModelUnavailable
from bakikhata.application.ports import Attempt, IntentModel
from bakikhata.domain.conversation.intent import IntentProposal
from bakikhata.infrastructure.runtime.breaker import BreakerState, CircuitBreaker


class BreakerIntentModel:
    def __init__(
        self,
        inner: IntentModel,
        breaker: CircuitBreaker,
        on_change: Callable[[BreakerState], None],
    ) -> None:
        self._inner = inner
        self._breaker = breaker
        self._on_change = on_change

    def read_intent(self, text: str, attempt: Attempt) -> IntentProposal:
        before = self._breaker.state
        if not self._breaker.allow():
            raise ModelUnavailable("breaker open")
        try:
            return self._call(text, attempt)
        finally:
            after = self._breaker.state
            if after is not before and after is not BreakerState.HALF_OPEN:
                self._on_change(after)

    def _call(self, text: str, attempt: Attempt) -> IntentProposal:
        try:
            proposal = self._inner.read_intent(text, attempt)
        except ModelReplyInvalid:
            self._breaker.succeeded()  # the server answered; only its words were wrong
            raise
        except Exception:  # timeouts, outages and anything unexpected: all count
            self._breaker.failed()
            raise
        self._breaker.succeeded()
        return proposal

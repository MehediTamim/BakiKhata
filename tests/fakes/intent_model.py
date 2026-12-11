"""An IntentModel that replays a script and records every call.
An Exception in the script is raised, as the real adapter raises it."""

from bakikhata.application.ports import Attempt
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.khata.entry import Tier
from tests.fakes.clock import FixedClock


class FakeIntentModel:
    def __init__(
        self,
        *script: IntentProposal | Exception,
        clock: FixedClock | None = None,
        takes_s: float = 0.0,
    ) -> None:
        self._script = list(script)
        self._clock = clock
        self._takes_s = takes_s
        self.calls: list[tuple[str, Attempt]] = []

    def read_intent(self, text: str, attempt: Attempt) -> IntentProposal:
        self.calls.append((text, attempt))
        if self._clock is not None:
            self._clock.advance(self._takes_s)
        if not self._script:
            raise AssertionError("unexpected model call")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def said(intent: Intent, customer_text: str = "", amount_text: str = "") -> IntentProposal:
    return IntentProposal(intent, customer_text, amount_text, Tier.LLM)

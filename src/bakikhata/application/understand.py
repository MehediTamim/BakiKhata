"""Ask the intent model, with the per-request budget: one call, one retry with a changed prompt.
A failure is a value, so the caller can ask the shopkeeper instead of guessing."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut, ModelUnavailable
from bakikhata.application.ports import Attempt
from bakikhata.application.session import Shop
from bakikhata.domain.conversation.budget import Budget, Exceeded, check_wall
from bakikhata.domain.conversation.intent import IntentProposal

Reason = Literal["unavailable", "timeout", "invalid", "llm_calls", "retries", "wall"]


@dataclass(frozen=True, slots=True)
class ModelFailed:
    reason: Reason


Understood = IntentProposal | ModelFailed


def understand(
    text: str, source: Literal["text", "voice"], shop: Shop, started: datetime
) -> Understood:
    budget = Budget(shop.settings.budget)
    spent = budget.spend_llm_call()
    if isinstance(spent, Exceeded):
        return ModelFailed("llm_calls")
    first = _call(shop, text, Attempt.FIRST)
    if first != ModelFailed("invalid"):
        return first
    elapsed_s = (shop.clock.now() - started).total_seconds()
    if check_wall(elapsed_s, source, shop.settings.budget) is not None:
        return ModelFailed("wall")
    if isinstance(spent.spend_retry(), Exceeded):
        return ModelFailed("retries")
    return _call(shop, text, Attempt.RETRY)


def _call(shop: Shop, text: str, attempt: Attempt) -> Understood:
    try:
        return shop.model.read_intent(text, attempt)
    except ModelUnavailable:
        return ModelFailed("unavailable")
    except ModelTimedOut:
        return ModelFailed("timeout")
    except ModelReplyInvalid:
        return ModelFailed("invalid")

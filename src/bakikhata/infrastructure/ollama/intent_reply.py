"""The JSON schema sent as Ollama `format`, and the strict parse of the model's reply.
Grammars do not enforce every schema keyword, so the reply is checked again here."""

import json
from collections.abc import Mapping
from typing import Final

from bakikhata.application.errors import ModelReplyInvalid
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.khata.entry import Tier

_KEYS: Final = frozenset({"intent", "customer_text", "amount_text"})
_INTENTS: Final = {i.value: i for i in Intent}

# The reply schema; a plain dict so the client can send it as JSON.
INTENT_SCHEMA: Final[Mapping[str, object]] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["intent", "customer_text", "amount_text"],
    "properties": {
        "intent": {"type": "string", "enum": [i.value for i in Intent]},
        "customer_text": {"type": "string"},
        "amount_text": {"type": "string"},
    },
}


def parse_reply(content: str) -> IntentProposal:
    """The reply as a proposal from the LLM tier; ModelReplyInvalid when it breaks the schema."""
    reply = _three_keys(content)
    intent, customer, amount = reply["intent"], reply["customer_text"], reply["amount_text"]
    if not isinstance(intent, str) or intent not in _INTENTS:
        raise ModelReplyInvalid("intent is not one of the Intent values")
    if not isinstance(customer, str) or not isinstance(amount, str):
        raise ModelReplyInvalid("customer_text and amount_text must be strings")
    return IntentProposal(_INTENTS[intent], customer.strip(), amount.strip(), Tier.LLM)


def _three_keys(content: str) -> dict[str, object]:
    # Messages never quote the reply: it may hold the shopkeeper's words.
    try:
        reply = json.loads(content, object_pairs_hook=_unique_keys)
    except (json.JSONDecodeError, RecursionError):
        raise ModelReplyInvalid("reply is not JSON") from None
    if not isinstance(reply, dict) or reply.keys() != _KEYS:
        raise ModelReplyInvalid("reply is not an object with exactly the three keys")
    return reply


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    # json.loads keeps the last of two equal keys; a reply that says two things is not read.
    if len({key for key, _ in pairs}) != len(pairs):
        raise ModelReplyInvalid("reply repeats a key")
    return dict(pairs)

"""Tests for the reply schema sent as Ollama `format` and the strict parse of the model's reply.
Valid JSON that breaks the schema must be rejected, since llama.cpp grammars miss some keywords."""

import json

import pytest

from bakikhata.application.errors import ModelReplyInvalid
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.khata.entry import Tier
from bakikhata.infrastructure.ollama.intent_reply import INTENT_SCHEMA, parse_reply

# The reply schema, copied literally (one line rewrapped): it is a contract the client must keep.
PLAN_05_SCHEMA = """
{"type": "object", "additionalProperties": false,
 "required": ["intent", "customer_text", "amount_text"],
 "properties": {
   "intent": {"type": "string", "enum": ["add_credit", "add_payment", "balance", "list_dues",
     "undo_last", "correct_last", "daily_summary", "reminder_draft", "add_customer", "unclear",
     "other"]},
   "customer_text": {"type": "string"},
   "amount_text": {"type": "string"}}}
"""


def test_schema_is_plan_05_text() -> None:
    expected = json.loads(PLAN_05_SCHEMA)
    assert json.loads(json.dumps(INTENT_SCHEMA)) == expected
    enum = INTENT_SCHEMA["properties"]["intent"]["enum"]  # type: ignore[index]
    assert enum == expected["properties"]["intent"]["enum"]


def test_schema_enum_is_the_intent_enum() -> None:
    enum = INTENT_SCHEMA["properties"]["intent"]["enum"]  # type: ignore[index]
    assert enum == [i.value for i in Intent]


def test_valid_reply_becomes_a_proposal() -> None:
    reply = '{"intent": "add_credit", "customer_text": " সেলিনা ", "amount_text": "২০০"}'
    assert parse_reply(reply) == IntentProposal(Intent.ADD_CREDIT, "সেলিনা", "২০০", Tier.LLM)


_MISSING = '{"intent": "add_credit", "customer_text": ""}'


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "[]",
        _MISSING,
        '{"intent": "add_credit", "customer_text": "", "amount_text": "", "note": "x"}',
        '{"intent": "ask", "customer_text": "", "amount_text": ""}',
        '{"intent": 5, "customer_text": "", "amount_text": ""}',
        '{"intent": "add_credit", "customer_text": null, "amount_text": ""}',
        '{"intent": "add_credit", "customer_text": "", "amount_text": 500}',
        '{"intent": "add_cr',
        '{"intent": "other", "intent": "add_credit", "customer_text": "", "amount_text": ""}',
        "[" * 100_000,
    ],
    ids=[
        "not-json",
        "array",
        "missing-key",
        "extra-key",
        "intent-outside-enum",
        "intent-not-string",
        "customer-null",
        "amount-number",
        "truncated",
        "duplicate-key",
        "deep-nesting",
    ],
)
def test_reply_that_breaks_the_schema_is_invalid(content: str) -> None:
    with pytest.raises(ModelReplyInvalid):
        parse_reply(content)

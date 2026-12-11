"""Tests for the Ollama intent model adapter, over ScriptedChat and httpx.MockTransport only.
Every failure in the matrix must leave as a model error, with the span noting it."""

import json

import httpx
import pytest

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut, ModelUnavailable
from bakikhata.application.ports import Attempt, IntentModel
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.khata.entry import Tier
from bakikhata.infrastructure.ollama.client import OllamaClient
from bakikhata.infrastructure.ollama.intent_model import OllamaIntentModel, chat_body
from bakikhata.infrastructure.ollama.intent_reply import INTENT_SCHEMA
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT, load_prompt
from tests.fakes.tracer import RecordingTracer
from tests.infrastructure.ollama.scripted_chat import ScriptedChat, reply

VALID = '{"intent": "balance", "customer_text": "Rubina", "amount_text": ""}'
OPTIONS = OllamaOptions()
PROMPT = load_prompt(DEFAULT_PROMPT)


def model_with(*script: object) -> tuple[OllamaIntentModel, ScriptedChat, RecordingTracer]:
    chat = ScriptedChat(*script)  # type: ignore[arg-type]
    tracer = RecordingTracer()
    return OllamaIntentModel(chat, PROMPT, OPTIONS, tracer), chat, tracer


def test_valid_reply_is_a_proposal() -> None:
    model, _, _ = model_with(reply(VALID))
    proposal = model.read_intent("Rubina koto baki", Attempt.FIRST)
    assert (proposal.intent, proposal.customer_text, proposal.amount_text, proposal.tier) == (
        Intent.BALANCE,
        "Rubina",
        "",
        Tier.LLM,
    )


def test_body_has_the_pinned_shape() -> None:
    model, chat, _ = model_with(reply(VALID))
    model.read_intent("Rubina koto baki", Attempt.FIRST)
    body = chat.bodies[0]
    assert body["model"] == "qwen3:4b-instruct"
    assert body["stream"] is False
    assert body["keep_alive"] == -1
    assert body["format"] == INTENT_SCHEMA
    assert body["options"] == {
        "temperature": 0.0,
        "repeat_penalty": 1.0,
        "num_ctx": 4096,
        "num_thread": 6,
        "num_predict": 256,
        "seed": 1,
    }
    assert "tools" not in body
    messages = body["messages"]
    assert isinstance(messages, list)
    assert [m["role"] for m in messages] == ["system", "user"]


def test_chat_body_matches_the_adapter_body() -> None:
    model, _, _ = model_with()
    text_messages = model.body("x", Attempt.FIRST)["messages"]
    assert isinstance(text_messages, list)
    assert chat_body(text_messages, OPTIONS) == model.body("x", Attempt.FIRST)


def test_timeout_comes_from_options() -> None:
    model, chat, _ = model_with(reply(VALID))
    model.read_intent("x", Attempt.FIRST)
    assert chat.timeouts == [8.0]


def test_retry_sends_the_changed_prompt() -> None:
    model, _, _ = model_with()
    first = model.body("Rubina koto baki", Attempt.FIRST)
    retry = model.body("Rubina koto baki", Attempt.RETRY)
    assert {k: v for k, v in first.items() if k != "messages"} == {
        k: v for k, v in retry.items() if k != "messages"
    }
    first_msgs, retry_msgs = first["messages"], retry["messages"]
    assert isinstance(first_msgs, list) and isinstance(retry_msgs, list)
    assert first_msgs[0] == retry_msgs[0]
    assert first_msgs[1]["content"] != retry_msgs[1]["content"]
    assert PROMPT.retry in retry_msgs[1]["content"]
    assert PROMPT.retry not in first_msgs[1]["content"]
    assert retry_msgs[1]["content"].replace(PROMPT.retry + "\n\n", "") == first_msgs[1]["content"]


@pytest.mark.parametrize(
    "content",
    [
        "not json at all",
        '{"intent": "ask", "customer_text": "", "amount_text": ""}',
        '{"intent": "balance", "customer_text": ""}',
    ],
)
def test_invalid_replies_raise_invalid(content: str) -> None:
    model, _, _ = model_with(reply(content))
    with pytest.raises(ModelReplyInvalid):
        model.read_intent("x", Attempt.FIRST)


@pytest.mark.parametrize("error", [ModelUnavailable("x"), ModelTimedOut("x")])
def test_down_and_slow_pass_through(error: Exception) -> None:
    model, _, _ = model_with(error)
    with pytest.raises(type(error)) as caught:
        model.read_intent("x", Attempt.FIRST)
    assert caught.value is error


def test_span_notes_tokens_time_and_outcome() -> None:
    model, _, tracer = model_with(reply(VALID))
    model.read_intent("x", Attempt.FIRST)
    record = tracer.last()
    assert record is not None
    (span,) = record.spans
    assert span.name == "llm.intent"
    assert dict(span.fields) == {
        "attempt": "first",
        "outcome": "valid",
        "cached": False,
        "model_ms": 3000.0,
        "prompt_tokens": 40,
        "output_tokens": 20,
        "load_ms": 0.0,
    }


def test_invalid_reply_is_noted_and_retry_attempt_named() -> None:
    model, _, tracer = model_with(reply("nope"))
    with pytest.raises(ModelReplyInvalid):
        model.read_intent("x", Attempt.RETRY)
    record = tracer.last()
    assert record is not None
    fields = record.spans[0].fields
    assert (fields["attempt"], fields["outcome"]) == ("retry", "invalid")


def test_failures_are_noted_on_the_span() -> None:
    model, _, tracer = model_with(ModelTimedOut("slow"), ModelUnavailable("down"))
    with pytest.raises(ModelTimedOut):
        model.read_intent("x", Attempt.FIRST)
    with pytest.raises(ModelUnavailable):
        model.read_intent("x", Attempt.FIRST)
    slow, down = (r.spans[0].fields for r in tracer.records)
    assert slow["outcome"] == "timeout"
    assert slow["model_ms"] == 8000.0
    assert slow["error"] == "ModelTimedOut"
    assert down["outcome"] == "unavailable"
    assert down["error"] == "ModelUnavailable"


def _http_model(handler: httpx.MockTransport) -> OllamaIntentModel:
    http = httpx.Client(transport=handler, base_url="http://ollama.test")
    return OllamaIntentModel(OllamaClient(http), PROMPT, OPTIONS, RecordingTracer())


def test_end_to_end_over_http() -> None:
    def ok(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["format"] == INTENT_SCHEMA
        return httpx.Response(200, json={"message": {"role": "assistant", "content": VALID}})

    proposal = _http_model(httpx.MockTransport(ok)).read_intent("x", Attempt.FIRST)
    assert proposal.intent is Intent.BALANCE


def test_runner_killed_is_unavailable() -> None:
    killed = httpx.MockTransport(lambda request: httpx.Response(500, json={"error": "killed"}))
    with pytest.raises(ModelUnavailable):
        _http_model(killed).read_intent("x", Attempt.FIRST)


def test_is_an_intent_model() -> None:
    model: IntentModel = OllamaIntentModel(ScriptedChat(), PROMPT, OPTIONS, RecordingTracer())
    assert model is not None

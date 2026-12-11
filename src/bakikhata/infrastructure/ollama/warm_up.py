"""Warm the model with the real prompt and runtime options before the first request.
A cold load is slow and a changed option reloads the runner, so both are avoided here."""

from dataclasses import dataclass
from typing import Final

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable
from bakikhata.application.ports import Attempt, Tracer
from bakikhata.infrastructure.ollama.client import ChatReply, OllamaClient
from bakikhata.infrastructure.ollama.intent_model import OllamaIntentModel
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import IntentPrompt

WARM_UP_MESSAGE: Final = "আজকের হিসাব"
_SERVE_HINT: Final = "ollama serve"


@dataclass(frozen=True, slots=True)
class Ready:
    seconds: float


@dataclass(frozen=True, slots=True)
class NotReady:
    hint: str


def warm_up(
    client: OllamaClient, prompt: IntentPrompt, options: OllamaOptions, tracer: Tracer
) -> Ready | NotReady:
    try:
        if client.digest(options.model) is None:
            return NotReady(f"ollama pull {options.model}")
        reply = _warm_call(client, prompt, options, tracer)
    except ModelTimedOut:
        return NotReady(f"{options.model} did not answer within {options.warm_up_timeout_s:.0f} s")
    except ModelUnavailable:
        return NotReady(_SERVE_HINT)
    # The reply is not parsed: even an invalid one has loaded the model and the prompt prefix.
    return Ready(reply.model_ms / 1000.0)


def _warm_call(
    client: OllamaClient, prompt: IntentPrompt, options: OllamaOptions, tracer: Tracer
) -> ChatReply:
    body = OllamaIntentModel(client, prompt, options, tracer).body(WARM_UP_MESSAGE, Attempt.FIRST)
    with tracer.span("llm.warm_up") as span:
        reply = client.chat(body, options.warm_up_timeout_s)
        span.note(prompt_tokens=reply.prompt_tokens, model_ms=reply.model_ms)
    return reply

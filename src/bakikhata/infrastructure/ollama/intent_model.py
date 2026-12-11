"""The IntentModel adapter over Ollama: one structured-output chat call per message.
Errors pass through unchanged; the llm.intent span notes what happened."""

from typing import Final

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut, ModelUnavailable
from bakikhata.application.ports import Attempt, Span, Tracer
from bakikhata.domain.conversation.intent import IntentProposal
from bakikhata.infrastructure.ollama.client import Chat, ChatReply
from bakikhata.infrastructure.ollama.intent_reply import INTENT_SCHEMA, parse_reply
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import IntentPrompt, messages

_KEEP_ALIVE: Final = -1  # keep the model loaded between calls


def chat_body(chat_messages: list[dict[str, str]], options: OllamaOptions) -> dict[str, object]:
    # No "tools" key: the schema in `format` is the only constraint.
    return {
        "model": options.model,
        "stream": False,
        "keep_alive": _KEEP_ALIVE,
        "format": INTENT_SCHEMA,
        "options": options.model_options(),
        "messages": chat_messages,
    }


class OllamaIntentModel:
    def __init__(
        self, chat: Chat, prompt: IntentPrompt, options: OllamaOptions, tracer: Tracer
    ) -> None:
        self._chat = chat
        self._prompt = prompt
        self._options = options
        self._tracer = tracer

    def body(self, text: str, attempt: Attempt) -> dict[str, object]:
        return chat_body(messages(self._prompt, text, attempt), self._options)

    def read_intent(self, text: str, attempt: Attempt) -> IntentProposal:
        with self._tracer.span("llm.intent") as span:
            span.note(attempt=attempt.value)
            try:
                reply = self._chat.chat(self.body(text, attempt), self._options.timeout_s)
            except ModelTimedOut:
                span.note(outcome="timeout", model_ms=self._options.timeout_s * 1000.0)
                raise
            except ModelUnavailable:
                span.note(outcome="unavailable")
                raise
            _note_reply(span, reply)
            try:
                proposal = parse_reply(reply.content)
            except ModelReplyInvalid:
                span.note(outcome="invalid")
                raise
            span.note(outcome="valid")
            return proposal


def _note_reply(span: Span, reply: ChatReply) -> None:
    span.note(
        cached=reply.cached,
        model_ms=reply.model_ms,
        prompt_tokens=reply.prompt_tokens,
        output_tokens=reply.output_tokens,
        load_ms=reply.load_ms,
    )

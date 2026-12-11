"""A scripted Chat fake for tests: replies and errors in order, calls recorded.
Shared by the intent-reader and cache tests."""

from collections.abc import Mapping

from bakikhata.infrastructure.ollama.client import ChatReply


def reply(content: str, model_ms: float = 3000.0) -> ChatReply:
    return ChatReply(
        content=content, model_ms=model_ms, prompt_tokens=40, output_tokens=20, load_ms=0.0
    )


class ScriptedChat:
    def __init__(self, *script: ChatReply | Exception) -> None:
        self._script = list(script)
        self.bodies: list[Mapping[str, object]] = []
        self.timeouts: list[float] = []

    def chat(self, body: Mapping[str, object], timeout_s: float) -> ChatReply:
        self.bodies.append(body)
        self.timeouts.append(timeout_s)
        if not self._script:
            raise AssertionError("unexpected chat call")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

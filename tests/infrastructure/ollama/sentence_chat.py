"""A Chat fake keyed by the sentence in the user message, for router and ablation tests.
A value is a reply text or an error to raise; a list is used one item per call."""

from collections.abc import Mapping, Sequence

from bakikhata.infrastructure.ollama.client import ChatReply

_MARK = "Message: "


class SentenceChat:
    def __init__(self, answers: Mapping[str, str | Exception | Sequence[str | Exception]]) -> None:
        self._answers = {
            k: [v] if isinstance(v, str | Exception) else list(v) for k, v in answers.items()
        }
        self.calls = 0
        self.bodies: list[Mapping[str, object]] = []

    def chat(self, body: Mapping[str, object], timeout_s: float) -> ChatReply:
        self.calls += 1
        self.bodies.append(body)
        messages = body["messages"]
        assert isinstance(messages, list)
        text = str(messages[-1]["content"]).rsplit(_MARK, 1)[1]
        script = self._answers.get(text)
        if not script:
            raise AssertionError(f"unexpected sentence {text!r}")
        item = script.pop(0) if len(script) > 1 else script[0]
        if isinstance(item, Exception):
            raise item
        return ChatReply(item, 3000.0, 40, 20, 0.0)

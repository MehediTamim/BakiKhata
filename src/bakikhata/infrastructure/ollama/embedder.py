"""The bge-m3 embedding adapter behind a one-method Embedder protocol.
One text per call; a timeout or a dead server leaves as a model error."""

from dataclasses import dataclass
from typing import Protocol

from bakikhata.infrastructure.ollama.client import EmbedReply, OllamaClient

_WARM_UP_TEXT = "আজকের হিসাব"


@dataclass(frozen=True, slots=True)
class EmbedOptions:
    model: str = "bge-m3:latest"
    timeout_s: float = 2.0
    warm_up_timeout_s: float = 60.0


class Embedder(Protocol):
    def embed(self, text: str) -> EmbedReply: ...


def embed_body(text: str, options: EmbedOptions) -> dict[str, object]:
    return {"model": options.model, "input": text, "keep_alive": -1, "truncate": True}


class OllamaEmbedder:
    def __init__(self, client: OllamaClient, options: EmbedOptions) -> None:
        self._client = client
        self._options = options

    def embed(self, text: str) -> EmbedReply:
        return self._client.embed(embed_body(text, self._options), self._options.timeout_s)

    def warm(self) -> None:
        body = embed_body(_WARM_UP_TEXT, self._options)
        self._client.embed(body, self._options.warm_up_timeout_s)

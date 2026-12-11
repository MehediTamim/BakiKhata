"""Tests for the bge-m3 embedding adapter, over httpx.MockTransport only.
Every transport failure must leave as a model error."""

import json
from collections.abc import Callable

import httpx
import pytest

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable
from bakikhata.infrastructure.ollama.client import OllamaClient
from bakikhata.infrastructure.ollama.embedder import EmbedOptions, OllamaEmbedder, embed_body

Handler = Callable[[httpx.Request], httpx.Response]


def embedder_for(handler: Handler) -> OllamaEmbedder:
    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://ollama.test")
    return OllamaEmbedder(OllamaClient(http), EmbedOptions())


def raising(exc: Exception) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    return handler


def test_embed_posts_the_pinned_body() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/embed"
        assert json.loads(request.content) == embed_body("করিম", EmbedOptions())
        return httpx.Response(200, json={"embeddings": [[0.5, 1, -2.0]]})

    reply = embedder_for(handler).embed("করিম")
    assert reply.vector == (0.5, 1.0, -2.0)
    assert isinstance(reply.vector, tuple)
    assert reply.model_ms >= 0


FAILURES = {
    "refused": (raising(httpx.ConnectError("no")), ModelUnavailable),
    "slow": (raising(httpx.ReadTimeout("slow")), ModelTimedOut),
    "http_500": (lambda r: httpx.Response(500), ModelUnavailable),
    "empty_object": (lambda r: httpx.Response(200, json={}), ModelUnavailable),
    "no_rows": (lambda r: httpx.Response(200, json={"embeddings": []}), ModelUnavailable),
    "empty_row": (lambda r: httpx.Response(200, json={"embeddings": [[]]}), ModelUnavailable),
    "text_row": (lambda r: httpx.Response(200, json={"embeddings": [["x"]]}), ModelUnavailable),
    "nan_row": (
        lambda r: httpx.Response(200, content=b'{"embeddings": [[NaN]]}'),
        ModelUnavailable,
    ),
    "inf_row": (
        lambda r: httpx.Response(200, content=b'{"embeddings": [[1, Infinity]]}'),
        ModelUnavailable,
    ),
}


@pytest.mark.parametrize("name", FAILURES)
def test_embed_failures_translate(name: str) -> None:
    handler, error = FAILURES[name]
    with pytest.raises(error):
        embedder_for(handler).embed("করিম")


def test_embed_options_defaults() -> None:
    options = EmbedOptions()
    assert options.model == "bge-m3:latest"
    assert (options.timeout_s, options.warm_up_timeout_s) == (2.0, 60.0)


def test_warm_sends_one_call_and_lets_errors_propagate() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content)["input"])
        return httpx.Response(200, json={"embeddings": [[1.0]]})

    embedder_for(handler).warm()
    assert seen == ["আজকের হিসাব"]
    with pytest.raises(ModelUnavailable):
        embedder_for(raising(httpx.ConnectError("no"))).warm()

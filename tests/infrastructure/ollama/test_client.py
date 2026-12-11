"""Tests for the Ollama HTTP client and options, over httpx.MockTransport only.
Every transport failure must leave as a model error."""

import json
from collections.abc import Callable

import httpx
import pytest

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.ollama.client import OllamaClient
from bakikhata.infrastructure.ollama.options import OllamaOptions

Handler = Callable[[httpx.Request], httpx.Response]
BODY = {"model": "qwen3:4b-instruct", "stream": False}
OK = {
    "message": {"role": "assistant", "content": "{}"},
    "prompt_eval_count": 31,
    "eval_count": 12,
    "load_duration": 5_000_000,
}


def client_for(handler: Handler) -> OllamaClient:
    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://ollama.test")
    return OllamaClient(http)


def raising(exc: Exception) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    return handler


def test_chat_posts_the_body_and_reads_the_reply() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        assert json.loads(request.content) == BODY
        return httpx.Response(200, json=OK)

    reply = client_for(handler).chat(BODY, 8.0)
    assert reply.content == "{}"
    assert reply.prompt_tokens == 31
    assert reply.output_tokens == 12
    assert reply.load_ms == 5.0
    assert reply.model_ms >= 0
    assert reply.cached is False


def test_missing_counts_are_none() -> None:
    reply = client_for(lambda r: httpx.Response(200, json={"message": {"content": "x"}})).chat(
        BODY, 8.0
    )
    assert (reply.prompt_tokens, reply.output_tokens, reply.load_ms) == (None, None, None)


def test_timeout_is_set_per_call() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.extensions["timeout"] == {
            "connect": 2.0,
            "read": 8.0,
            "write": 8.0,
            "pool": 8.0,
        }
        return httpx.Response(200, json=OK)

    client_for(handler).chat(BODY, 8.0)


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (httpx.ConnectError("down"), ModelUnavailable),
        (httpx.ConnectTimeout("slow"), ModelUnavailable),
        (httpx.RemoteProtocolError("killed"), ModelUnavailable),
        (httpx.ReadTimeout("slow"), ModelTimedOut),
        (httpx.WriteTimeout("slow"), ModelTimedOut),
        (httpx.PoolTimeout("slow"), ModelTimedOut),
    ],
)
def test_transport_failures_translate(exc: Exception, expected: type[Exception]) -> None:
    with pytest.raises(expected):
        client_for(raising(exc)).chat(BODY, 8.0)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(404, json={"error": "model 'qwen3:4b-instruct' not found"}),
        httpx.Response(500, text="out of memory"),
        httpx.Response(503, text=""),
    ],
)
def test_http_errors_are_unavailable(response: httpx.Response) -> None:
    with pytest.raises(ModelUnavailable, match=f"http {response.status_code}"):
        client_for(lambda r: response).chat(BODY, 8.0)


@pytest.mark.parametrize(
    "content",
    [b"not json", b'{"message": {}}', b'{"error": "x"}', b'{"message": {"content": 5}}', b"[]"],
)
def test_bad_envelope_is_unavailable(content: bytes) -> None:
    with pytest.raises(ModelUnavailable, match="bad ollama envelope"):
        client_for(lambda r: httpx.Response(200, content=content)).chat(BODY, 8.0)


def test_digest_of_an_installed_tag() -> None:
    tags = {"models": [{"name": "qwen3:4b-instruct", "digest": "sha256:ab"}]}
    assert client_for(lambda r: httpx.Response(200, json=tags)).digest("qwen3:4b-instruct") == (
        "sha256:ab"
    )


def test_missing_tag_has_no_digest() -> None:
    tags = {"models": [{"name": "other:1", "digest": "sha256:cd"}]}
    assert client_for(lambda r: httpx.Response(200, json=tags)).digest("qwen3:4b-instruct") is None


def test_digest_uses_a_three_second_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        assert request.extensions["timeout"]["read"] == 3.0
        return httpx.Response(200, json={"models": []})

    client_for(handler).digest("m")


@pytest.mark.parametrize(
    "handler",
    [
        raising(httpx.ConnectError("down")),
        raising(httpx.ReadTimeout("slow")),
        lambda r: httpx.Response(500),
    ],
)
def test_tags_unreachable_is_unavailable(handler: Handler) -> None:
    with pytest.raises(ModelUnavailable):
        client_for(handler).digest("qwen3:4b-instruct")


def test_options_match_settings() -> None:
    options = OllamaOptions()
    assert options.timeout_s == Settings().llm_timeout_s
    assert options.num_predict == Settings().budget.max_tokens_per_call
    assert options.model_options() == {
        "temperature": 0.0,
        "repeat_penalty": 1.0,
        "num_ctx": 4096,
        "num_thread": 6,
        "num_predict": 256,
        "seed": 1,
    }


@pytest.mark.parametrize(
    "exc",
    [httpx.DecodingError("gzip"), httpx.TooManyRedirects("loop"), OSError("socket")],
)
def test_other_request_failures_are_unavailable(exc: Exception) -> None:
    with pytest.raises(ModelUnavailable):
        client_for(raising(exc)).chat(BODY, 8.0)
    with pytest.raises(ModelUnavailable):
        client_for(raising(exc)).digest("m")


@pytest.mark.parametrize(
    "content", [b"not json", b'{"models": "x"}', b'{"error": "x"}', b"{}", b'{"models": [5]}']
)
def test_malformed_tags_are_not_a_missing_model(content: bytes) -> None:
    with pytest.raises(ModelUnavailable, match="bad ollama envelope"):
        client_for(lambda r: httpx.Response(200, content=content)).digest("m")

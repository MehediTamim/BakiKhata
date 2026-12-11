"""Tests for the LLM warm-up, over httpx.MockTransport only.
Warm-up sends one real prompt with the runtime options so the first request is not cold."""

import json

import httpx

from bakikhata.infrastructure.ollama.client import OllamaClient
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT, load_prompt
from bakikhata.infrastructure.ollama.warm_up import WARM_UP_MESSAGE, NotReady, Ready, warm_up
from tests.fakes.tracer import RecordingTracer

OPTIONS = OllamaOptions()
PROMPT = load_prompt(DEFAULT_PROMPT)
TAGS = {"models": [{"name": "qwen3:4b-instruct", "digest": "abc"}]}


class Server:
    def __init__(self, tags: object = TAGS, chat: object = "{}", down: bool = False) -> None:
        self.chat_bodies: list[dict[str, object]] = []
        self.timeouts: list[object] = []
        self._tags, self._chat, self._down = tags, chat, down

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if self._down:
            raise httpx.ConnectError("refused")
        if request.url.path == "/api/tags":
            return httpx.Response(200, json=self._tags)
        self.chat_bodies.append(json.loads(request.content))
        self.timeouts.append(request.extensions["timeout"]["read"])
        if isinstance(self._chat, Exception):
            raise self._chat
        message = {"role": "assistant", "content": self._chat}
        return httpx.Response(
            200, json={"message": message, "prompt_eval_count": 900, "eval_count": 5}
        )


def run(server: Server) -> tuple[Ready | NotReady, RecordingTracer]:
    http = httpx.Client(transport=httpx.MockTransport(server), base_url="http://ollama.test")
    tracer = RecordingTracer()
    return warm_up(OllamaClient(http), PROMPT, OPTIONS, tracer), tracer


def test_ready_after_one_real_prompt_call() -> None:
    server = Server()
    result, tracer = run(server)
    assert isinstance(result, Ready)
    (body,) = server.chat_bodies
    assert body["messages"][0]["content"] == PROMPT.system  # type: ignore[index]
    assert WARM_UP_MESSAGE in body["messages"][1]["content"]  # type: ignore[index]
    assert body["options"] == OPTIONS.model_options()
    assert server.timeouts == [60.0]
    record = tracer.last()
    assert record is not None
    assert record.spans[0].name == "llm.warm_up"
    assert record.spans[0].fields["prompt_tokens"] == 900


def test_missing_tag_gives_the_pull_hint() -> None:
    result, _ = run(Server(tags={"models": []}))
    assert result == NotReady("ollama pull qwen3:4b-instruct")


def test_server_down_gives_the_serve_hint() -> None:
    result, _ = run(Server(down=True))
    assert result == NotReady("ollama serve")


def test_invalid_warm_reply_is_still_ready() -> None:
    result, _ = run(Server(chat="not json"))
    assert isinstance(result, Ready)


def test_slow_load_is_not_ready() -> None:
    result, _ = run(Server(chat=httpx.ReadTimeout("slow")))
    assert result == NotReady("qwen3:4b-instruct did not answer within 60 s")


def test_chat_failure_gives_the_serve_hint() -> None:
    result, _ = run(Server(chat=httpx.ConnectError("gone")))
    assert result == NotReady("ollama serve")

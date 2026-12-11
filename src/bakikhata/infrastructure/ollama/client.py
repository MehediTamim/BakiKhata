"""Sync HTTP client for Ollama /api/chat, /api/embed and /api/tags.
httpx errors never leave: each becomes ModelUnavailable or ModelTimedOut."""

import math
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

import httpx

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable

_TAGS_TIMEOUT_S = 3.0
_TIMEOUTS = (httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout)


@dataclass(frozen=True, slots=True)
class ChatReply:
    content: str  # the model's message text, unparsed
    model_ms: float  # wall time of the call as measured when it was made
    prompt_tokens: int | None  # prompt_eval_count: only the uncached tail
    output_tokens: int | None  # eval_count
    load_ms: float | None  # load_duration / 1e6
    cached: bool = False


@dataclass(frozen=True, slots=True)
class EmbedReply:
    vector: tuple[float, ...]
    model_ms: float
    cached: bool = False


class Chat(Protocol):
    def chat(self, body: Mapping[str, object], timeout_s: float) -> ChatReply: ...


class OllamaClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def chat(self, body: Mapping[str, object], timeout_s: float) -> ChatReply:
        timeout = httpx.Timeout(timeout_s, connect=min(2.0, timeout_s))
        started = time.perf_counter()
        response = self._send("POST", "/api/chat", timeout, body)
        model_ms = (time.perf_counter() - started) * 1000.0
        return _reply(_envelope(response), model_ms)

    def embed(self, body: Mapping[str, object], timeout_s: float) -> EmbedReply:
        timeout = httpx.Timeout(timeout_s, connect=min(2.0, timeout_s))
        started = time.perf_counter()
        response = self._send("POST", "/api/embed", timeout, body)
        model_ms = (time.perf_counter() - started) * 1000.0
        return EmbedReply(_vector(_envelope(response)), model_ms)

    def digest(self, model: str) -> str | None:
        try:
            response = self._send("GET", "/api/tags", httpx.Timeout(_TAGS_TIMEOUT_S))
        except ModelTimedOut as exc:  # a slow tag list is not a slow answer
            raise ModelUnavailable("ollama /api/tags timed out") from exc
        for entry in _models(_envelope(response)):
            if model in (entry.get("name"), entry.get("model")):
                digest = entry.get("digest")
                return digest if isinstance(digest, str) else None
        return None

    def _send(
        self,
        method: str,
        path: str,
        timeout: httpx.Timeout,
        body: Mapping[str, object] | None = None,
    ) -> httpx.Response:
        try:
            response = self._http.request(method, path, timeout=timeout, json=body)
        except _TIMEOUTS as exc:
            raise ModelTimedOut(f"ollama {path} timed out") from exc
        except (httpx.RequestError, OSError) as exc:
            raise ModelUnavailable(f"ollama {path} unreachable: {type(exc).__name__}") from exc
        if response.is_error:
            raise ModelUnavailable(f"ollama http {response.status_code}")
        return response


def _envelope(response: httpx.Response) -> dict[str, object]:
    try:
        data = response.json()
    except ValueError as exc:
        raise ModelUnavailable("bad ollama envelope") from exc
    if not isinstance(data, dict) or "error" in data:
        raise ModelUnavailable("bad ollama envelope")
    return data


def _models(data: dict[str, object]) -> list[dict[str, object]]:
    models = data.get("models")
    if not isinstance(models, list) or not all(isinstance(m, dict) for m in models):
        raise ModelUnavailable("bad ollama envelope")
    return models


def _reply(data: dict[str, object], model_ms: float) -> ChatReply:
    message = data.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        raise ModelUnavailable("bad ollama envelope")
    load = _count(data.get("load_duration"))
    return ChatReply(
        content=content,
        model_ms=model_ms,
        prompt_tokens=_count(data.get("prompt_eval_count")),
        output_tokens=_count(data.get("eval_count")),
        load_ms=None if load is None else load / 1e6,
    )


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _vector(data: dict[str, object]) -> tuple[float, ...]:
    rows = data.get("embeddings")
    row = rows[0] if isinstance(rows, list) and len(rows) == 1 else None
    numbers = isinstance(row, list) and row and all(_is_number(v) for v in row)
    if not numbers:
        raise ModelUnavailable("bad ollama envelope")
    return tuple(float(v) for v in row)  # type: ignore[union-attr]


def _is_number(value: object) -> bool:
    finite = isinstance(value, int | float) and math.isfinite(value)
    return finite and not isinstance(value, bool)

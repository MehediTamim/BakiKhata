"""Record-and-replay cache behind the Chat protocol, so a model run is reproducible.
The file holds keys and replies only, never the message text."""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable
from bakikhata.infrastructure.ollama.client import Chat, ChatReply

_IGNORED = frozenset({"keep_alive", "stream"})  # runner knobs: they never change the answer
_REPLY_FIELDS = frozenset(
    {"kind", "key", "outcome", "content", "model_ms", "prompt_tokens", "output_tokens", "load_ms"}
)


class CacheMiss(Exception):  # noqa: N818 (name fixed by the plan)
    """Replay found no line for a key; the run stops."""


class RunAborted(Exception):  # noqa: N818 (name fixed by the plan)
    """Ollama went away while recording, or the cache file cannot be read or written."""


@dataclass(frozen=True, slots=True)
class Stored:
    outcome: Literal["reply", "timeout"]
    reply: ChatReply | None  # None for a timeout
    model_ms: float


def cache_key(digest: str, body: Mapping[str, object]) -> str:
    kept = {name: value for name, value in body.items() if name not in _IGNORED}
    canonical = json.dumps(
        {"digest": digest, "body": kept}, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def read_header(path: Path) -> tuple[str, str]:
    try:
        with path.open(encoding="utf-8") as handle:
            first = handle.readline()
    except OSError as exc:
        raise _unusable(path, exc) from exc
    return _header(first)


def _header(line: str) -> tuple[str, str]:
    data = _parse(line, 1)
    model, digest = data.get("model"), data.get("digest")
    if data.get("kind") != "header" or not isinstance(model, str) or not isinstance(digest, str):
        raise ValueError("cache line 1: not a header")
    return model, digest


def _parse(line: str, number: int) -> dict[str, object]:
    try:
        data = json.loads(line)
    except json.JSONDecodeError as exc:
        raise RunAborted(f"cache line {number}: not valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError(f"cache line {number}: not an object")
    return data


def _number(value: object) -> float | None:
    ok = isinstance(value, int | float) and not isinstance(value, bool) and value >= 0
    return float(value) if ok else None  # type: ignore[arg-type]


def _count(value: object) -> int | None:
    ok = isinstance(value, int) and not isinstance(value, bool) and value >= 0
    return value if ok else None  # type: ignore[return-value]


def _stored(data: dict[str, object], number: int) -> Stored:
    if data.get("kind") != "reply" or set(data) != _REPLY_FIELDS:
        raise ValueError(f"cache line {number}: unknown or missing key")
    model_ms = _number(data["model_ms"])
    if model_ms is None:
        raise ValueError(f"cache line {number}: bad model_ms")
    if data["outcome"] == "timeout":
        return Stored("timeout", None, model_ms)
    content, load = data["content"], data["load_ms"]
    tokens = (data["prompt_tokens"], data["output_tokens"])
    bad_tokens = any(t is not None and _count(t) is None for t in tokens)
    bad_load = load is not None and _number(load) is None
    if data["outcome"] != "reply" or not isinstance(content, str) or bad_tokens or bad_load:
        raise ValueError(f"cache line {number}: bad reply fields")
    chat_reply = ChatReply(
        content=content,
        model_ms=model_ms,
        prompt_tokens=_count(tokens[0]),
        output_tokens=_count(tokens[1]),
        load_ms=None if load is None else _number(load),
        cached=True,
    )
    return Stored("reply", chat_reply, model_ms)


def _unusable(path: Path, exc: OSError) -> RunAborted:
    return RunAborted(f"cache file {path}: {exc}")


class ResponseCache:
    def __init__(self, path: Path, model: str, digest: str) -> None:
        self._path = path
        self.digest = digest
        self._entries: dict[str, Stored] = {}
        try:
            fresh = not path.exists() or path.stat().st_size == 0  # empty file: no cache yet
            if fresh:
                self._append({"kind": "header", "model": model, "digest": digest})
        except OSError as exc:
            raise _unusable(path, exc) from exc
        if not fresh:
            self._load(model, digest)

    def get(self, key: str) -> Stored | None:
        return self._entries.get(key)

    def put(self, key: str, stored: Stored) -> None:
        if key in self._entries:
            raise ValueError("cache key already present")
        r = stored.reply
        self._append(
            {
                "kind": "reply", "key": key, "outcome": stored.outcome,
                "content": r and r.content, "model_ms": stored.model_ms,
                "prompt_tokens": r and r.prompt_tokens,
                "output_tokens": r and r.output_tokens, "load_ms": r and r.load_ms,
            }
        )  # fmt: skip
        # a later hit is a replay, whatever the stored object says
        self._entries[key] = stored if r is None else replace(stored, reply=replace(r, cached=True))

    def _append(self, line: dict[str, object]) -> None:
        try:
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(line, ensure_ascii=False) + "\n")
                handle.flush()
        except OSError as exc:
            raise _unusable(self._path, exc) from exc

    def _load(self, model: str, digest: str) -> None:
        try:
            lines = self._path.read_text(encoding="utf-8").splitlines(keepends=True)
        except OSError as exc:
            raise _unusable(self._path, exc) from exc
        if not lines or not lines[-1].endswith("\n"):
            raise ValueError(f"cache line {max(len(lines), 1)}: torn tail")
        if _header(lines[0]) != (model, digest):
            raise ValueError("cache header: model or digest differs from the one asked")
        for number, line in enumerate(lines[1:], start=2):
            data = _parse(line, number)
            key = data.get("key")
            stored = _stored(data, number)
            if not isinstance(key, str) or key in self._entries:
                raise ValueError(f"cache line {number}: missing or repeated key")
            self._entries[key] = stored


class CachedChat:
    def __init__(self, cache: ResponseCache, inner: Chat | None) -> None:
        self._cache = cache
        self._inner = inner

    def chat(self, body: Mapping[str, object], timeout_s: float) -> ChatReply:
        key = cache_key(self._cache.digest, body)
        stored = self._cache.get(key)
        if stored is not None:
            if stored.reply is None:
                raise ModelTimedOut("recorded timeout")
            return stored.reply
        if self._inner is None:
            raise CacheMiss(key)
        return self._record(self._inner, key, body, timeout_s)

    def _record(
        self, inner: Chat, key: str, body: Mapping[str, object], timeout_s: float
    ) -> ChatReply:
        try:
            answer = inner.chat(body, timeout_s)
        except ModelTimedOut:
            self._cache.put(key, Stored("timeout", None, timeout_s * 1000.0))
            raise
        except ModelUnavailable as exc:
            raise RunAborted("ollama became unavailable while recording") from exc
        self._cache.put(key, Stored("reply", answer, answer.model_ms))
        return answer

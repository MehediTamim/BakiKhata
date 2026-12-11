"""Record-and-replay cache for embedding vectors, as float32 base64 lines.
The file holds keys and vectors only, never the message text."""

import base64
import hashlib
import json
import math
import struct
from dataclasses import replace
from pathlib import Path

from bakikhata.application.errors import ModelUnavailable
from bakikhata.infrastructure.ollama.client import EmbedReply
from bakikhata.infrastructure.ollama.embedder import Embedder
from bakikhata.infrastructure.ollama.response_cache import CacheMiss, RunAborted


def vector_key(model: str, digest: str, text: str) -> str:
    canonical = json.dumps(
        {"model": model, "digest": digest, "text": text}, sort_keys=True, ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _pack(vector: tuple[float, ...]) -> str:
    # checked before any write, so a bad vector never leaves an unloadable line on disk
    if not vector or not all(math.isfinite(v) for v in vector):
        raise ValueError("vector is empty or not finite")
    try:
        return base64.b64encode(struct.pack(f"<{len(vector)}f", *vector)).decode("ascii")
    except OverflowError as exc:
        raise ValueError("vector does not fit float32") from exc


def _unpack(text: str) -> tuple[float, ...]:
    raw = base64.b64decode(text, validate=True)
    if not raw or len(raw) % 4:
        raise ValueError("not float32 data")
    return struct.unpack(f"<{len(raw) // 4}f", raw)


def _parse(line: str, number: int) -> dict[str, object]:
    try:
        data = json.loads(line)
    except json.JSONDecodeError as exc:
        raise RunAborted(f"vector cache line {number}: not valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError(f"vector cache line {number}: not an object")
    return data


def _header(line: str) -> tuple[object, object]:
    data = _parse(line, 1)
    if data.get("kind") != "header":
        raise ValueError("vector cache line 1: not a header")
    return data.get("model"), data.get("digest")


def _entry(data: dict[str, object], number: int) -> tuple[str, EmbedReply]:
    key, packed, ms = data.get("key"), data.get("vector"), data.get("model_ms")
    ms_ok = isinstance(ms, int | float) and not isinstance(ms, bool) and 0 <= ms < math.inf
    if data.get("kind") != "vector" or not isinstance(key, str) or not ms_ok:
        raise ValueError(f"vector cache line {number}: unknown or missing key")
    try:
        vector = _unpack(str(packed))
    except ValueError as exc:  # binascii.Error is a ValueError
        raise ValueError(f"vector cache line {number}: bad vector") from exc
    return key, EmbedReply(vector, float(ms), cached=True)  # type: ignore[arg-type]


class VectorCache:
    def __init__(self, path: Path, model: str, digest: str) -> None:
        self._path = path
        self._entries: dict[str, EmbedReply] = {}
        self._length: int | None = None
        try:
            fresh = not path.exists() or path.stat().st_size == 0
        except OSError as exc:
            raise RunAborted(f"vector cache {path}: {exc}") from exc
        if fresh:
            self._append({"kind": "header", "model": model, "digest": digest})
        else:
            self._load(model, digest)

    def get(self, key: str) -> EmbedReply | None:
        return self._entries.get(key)

    def put(self, key: str, reply: EmbedReply) -> EmbedReply:
        if key in self._entries:
            raise ValueError("vector key already present")
        if self._length not in (None, len(reply.vector)):
            raise ValueError("vector length differs from the file's")
        packed = _pack(reply.vector)
        self._append({"kind": "vector", "key": key, "vector": packed, "model_ms": reply.model_ms})
        self._length = len(reply.vector)
        # float32 round trip, so record and replay give identical numbers
        stored = replace(reply, vector=_unpack(packed), cached=True)
        self._entries[key] = stored
        return stored

    def _append(self, line: dict[str, object]) -> None:
        try:
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(line, ensure_ascii=False) + "\n")
                handle.flush()
        except OSError as exc:
            raise RunAborted(f"vector cache {self._path}: {exc}") from exc

    def _load(self, model: str, digest: str) -> None:
        try:
            lines = self._path.read_text(encoding="utf-8").splitlines(keepends=True)
        except OSError as exc:
            raise RunAborted(f"vector cache {self._path}: {exc}") from exc
        if not lines or not lines[-1].endswith("\n"):
            raise ValueError(f"vector cache line {max(len(lines), 1)}: torn tail")
        if _header(lines[0]) != (model, digest):
            raise ValueError("vector cache header: model or digest differs from the one asked")
        for number, line in enumerate(lines[1:], start=2):
            key, reply = _entry(_parse(line, number), number)
            if key in self._entries or self._length not in (None, len(reply.vector)):
                raise ValueError(f"vector cache line {number}: repeated key or length")
            self._length = len(reply.vector)
            self._entries[key] = reply


class CachedEmbedder:
    def __init__(self, cache: VectorCache, inner: Embedder | None, model: str, digest: str) -> None:
        self._cache = cache
        self._inner = inner
        self._model = model
        self._digest = digest

    def embed(self, text: str) -> EmbedReply:
        key = vector_key(self._model, self._digest, text)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        if self._inner is None:
            raise CacheMiss(key)
        try:
            fresh = self._inner.embed(text)
        except ModelUnavailable as exc:
            raise RunAborted("ollama became unavailable while embedding") from exc
        # ModelTimedOut propagates: a slow answer is never stored
        return replace(self._cache.put(key, fresh), cached=False)

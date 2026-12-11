"""Tests for the record-and-replay vector cache, on tmp_path files only.
No socket, no Ollama: the inner embedder is a hand-written fake."""

import json
from pathlib import Path

import pytest

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable
from bakikhata.infrastructure.ollama.client import EmbedReply
from bakikhata.infrastructure.ollama.response_cache import CacheMiss, RunAborted
from bakikhata.infrastructure.ollama.vector_cache import (
    CachedEmbedder,
    VectorCache,
    vector_key,
)

MODEL, DIGEST = "bge-m3:latest", "d1"


class ScriptedEmbedder:
    def __init__(self, *script: EmbedReply | Exception) -> None:
        self._script = list(script)
        self.calls = 0

    def embed(self, text: str) -> EmbedReply:
        self.calls += 1
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _cache(path: Path) -> VectorCache:
    return VectorCache(path, MODEL, DIGEST)


def _embedder(path: Path, inner: ScriptedEmbedder | None) -> CachedEmbedder:
    return CachedEmbedder(_cache(path), inner, MODEL, DIGEST)


def test_vector_key_changes_with_model_digest_and_text() -> None:
    keys = {vector_key(MODEL, DIGEST, "a"), vector_key("m2", DIGEST, "a"),
            vector_key(MODEL, "d2", "a"), vector_key(MODEL, DIGEST, "b")}  # fmt: skip
    assert len(keys) == 4


def test_record_stores_once_and_replays_without_inner(tmp_path: Path) -> None:
    path = tmp_path / "v.jsonl"
    inner = ScriptedEmbedder(EmbedReply((0.1, 0.2), 5.0))
    recorder = _embedder(path, inner)
    first, second = recorder.embed("করিম"), recorder.embed("করিম")
    replayed = _embedder(path, None).embed("করিম")
    assert first.cached is False and second.cached is True and replayed.cached is True
    assert first.vector == second.vector == replayed.vector
    assert inner.calls == 1


def test_replay_miss_raises_cache_miss(tmp_path: Path) -> None:
    with pytest.raises(CacheMiss):
        _embedder(tmp_path / "v.jsonl", None).embed("x")


def test_unavailable_aborts_and_stores_nothing(tmp_path: Path) -> None:
    path = tmp_path / "v.jsonl"
    with pytest.raises(RunAborted):
        _embedder(path, ScriptedEmbedder(ModelUnavailable("down"))).embed("x")
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1


def test_timeout_is_not_stored(tmp_path: Path) -> None:
    path = tmp_path / "v.jsonl"
    with pytest.raises(ModelTimedOut):
        _embedder(path, ScriptedEmbedder(ModelTimedOut("slow"))).embed("x")
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1


def test_header_mismatch_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "v.jsonl"
    _cache(path)
    with pytest.raises(ValueError, match="digest"):
        VectorCache(path, MODEL, "other")


def _line(key: str, vector: str = "AACAPw==", ms: float = 1.0) -> str:
    return json.dumps({"kind": "vector", "key": key, "vector": vector, "model_ms": ms}) + "\n"


BAD_TAILS: dict[str, tuple[str, int, type[Exception]]] = {
    "not_json": ("{oops\n", 2, RunAborted),
    "bad_base64": (_line("a", "!!!"), 2, ValueError),
    "other_length": (_line("a") + _line("b", "AACAPwAAAEA="), 3, ValueError),
    "torn_tail": (_line("a").rstrip("\n"), 2, ValueError),
    "infinite_ms": (_line("a", ms=float("inf")), 2, ValueError),
}


@pytest.mark.parametrize("name", BAD_TAILS)
def test_bad_lines_name_their_number(tmp_path: Path, name: str) -> None:
    path = tmp_path / "v.jsonl"
    _cache(path)
    tail, number, error = BAD_TAILS[name]
    with path.open("a", encoding="utf-8") as handle:
        handle.write(tail)
    with pytest.raises(error, match=f"line {number}"):
        _cache(path)


def test_file_holds_no_text(tmp_path: Path) -> None:
    path = tmp_path / "v.jsonl"
    _embedder(path, ScriptedEmbedder(EmbedReply((1.0,), 1.0))).embed("SECRET-SENTENCE")
    assert "SECRET-SENTENCE" not in path.read_text(encoding="utf-8")


def test_put_refuses_a_repeated_key_and_a_new_length(tmp_path: Path) -> None:
    cache = _cache(tmp_path / "v.jsonl")
    cache.put("k", EmbedReply((1.0, 2.0), 1.0))
    with pytest.raises(ValueError, match="already"):
        cache.put("k", EmbedReply((1.0, 2.0), 1.0))
    with pytest.raises(ValueError, match="length"):
        cache.put("k2", EmbedReply((1.0,), 1.0))


def test_vectors_are_little_endian_float32(tmp_path: Path) -> None:
    path = tmp_path / "v.jsonl"
    _cache(path).put("k", EmbedReply((1.0,), 1.0))
    assert '"AACAPw=="' in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("vector", [(), (float("nan"),), (float("inf"),), (1e39,)])
def test_put_refuses_unstorable_vectors_and_writes_nothing(
    tmp_path: Path, vector: tuple[float, ...]
) -> None:
    path = tmp_path / "v.jsonl"
    with pytest.raises(ValueError, match="vector"):
        _cache(path).put("k", EmbedReply(vector, 1.0))
    assert _cache(path).get("k") is None  # the file still loads: nothing was appended

"""Tests for the record-and-replay response cache, on tmp_path files only.
No socket, no Ollama: the inner chat is a ScriptedChat."""

import copy
from collections.abc import Callable
from pathlib import Path

import pytest

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable
from bakikhata.infrastructure.ollama.response_cache import (
    CachedChat,
    CacheMiss,
    ResponseCache,
    RunAborted,
    Stored,
    cache_key,
)
from tests.infrastructure.ollama.scripted_chat import ScriptedChat, reply

Body = dict[str, object]


def make_body(user: str = "U") -> Body:
    return {
        "model": "qwen3:4b-instruct",
        "messages": [
            {"role": "system", "content": "SYS"},
            {"role": "user", "content": "example line"},
            {"role": "user", "content": user},
        ],
        "options": {"temperature": 0.0, "num_ctx": 4096, "seed": 1},
        "format": {"type": "object", "required": ["intent"]},
        "keep_alive": -1,
        "stream": False,
    }


def _edit(change: Callable[[Body], None]) -> Body:
    body = copy.deepcopy(make_body())
    change(body)
    return body


def _message(index: int, text: str) -> Callable[[Body], None]:
    def change(body: Body) -> None:
        body["messages"][index]["content"] = text  # type: ignore[index]

    return change


def _option(key: str, value: object) -> Callable[[Body], None]:
    return lambda body: body["options"].update({key: value})  # type: ignore[attr-defined]


CHANGES = {
    "message": _message(2, "other"),
    "system": _message(0, "SYS2"),
    "example": _message(1, "other example"),
    "retry_note": lambda b: b["messages"].append({"role": "user", "content": "retry"}),
    "option_temperature": _option("temperature", 0.5),
    "option_num_ctx": _option("num_ctx", 2048),
    "option_seed": _option("seed", 2),
    "format": lambda b: b.update(format={"type": "object", "required": ["x"]}),
    "model": lambda b: b.update(model="other:tag"),
}


@pytest.mark.parametrize("name", CHANGES)
def test_key_changes_with_each_input(name: str) -> None:
    assert cache_key("d", _edit(CHANGES[name])) != cache_key("d", make_body())


def test_key_changes_with_digest() -> None:
    assert cache_key("a", make_body()) != cache_key("b", make_body())


def test_key_ignores_keep_alive_and_stream() -> None:
    body = _edit(lambda b: b.update(keep_alive="5m", stream=True))
    assert cache_key("d", body) == cache_key("d", make_body())


def _cache(path: Path, digest: str = "dig") -> ResponseCache:
    return ResponseCache(path, "qwen3:4b-instruct", digest)


def test_record_stores_a_miss_once(tmp_path: Path) -> None:
    inner = ScriptedChat(reply('{"a": 1}', 3100.0))
    chat = CachedChat(_cache(tmp_path / "c.jsonl"), inner)
    first = chat.chat(make_body(), 8.0)
    second = chat.chat(make_body(), 8.0)
    assert len(inner.bodies) == 1
    assert first.cached is False and second.cached is True
    assert (second.content, second.model_ms) == (first.content, first.model_ms)
    assert (second.prompt_tokens, second.output_tokens) == (40, 20)


def test_replay_reads_a_recorded_file_without_inner(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    CachedChat(_cache(path), ScriptedChat(reply("R"))).chat(make_body(), 8.0)
    got = CachedChat(_cache(path), None).chat(make_body(), 8.0)
    assert got.content == "R" and got.cached is True


def test_replay_miss_raises_cache_miss(tmp_path: Path) -> None:
    with pytest.raises(CacheMiss):
        CachedChat(_cache(tmp_path / "c.jsonl"), None).chat(make_body(), 8.0)


def test_timeout_is_recorded_and_replayed(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    with pytest.raises(ModelTimedOut):
        CachedChat(_cache(path), ScriptedChat(ModelTimedOut("slow"))).chat(make_body(), 8.0)
    stored = _cache(path).get(cache_key("dig", make_body()))
    assert stored == Stored("timeout", None, 8000.0)
    with pytest.raises(ModelTimedOut):
        CachedChat(_cache(path), None).chat(make_body(), 8.0)


def test_unavailable_aborts_and_is_not_stored(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    with pytest.raises(RunAborted):
        CachedChat(_cache(path), ScriptedChat(ModelUnavailable("down"))).chat(make_body(), 8.0)
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1

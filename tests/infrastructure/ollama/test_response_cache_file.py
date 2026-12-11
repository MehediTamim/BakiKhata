"""Tests for the response cache file: header, corrupt lines, and unusable paths.
tmp_path only; no socket, no Ollama."""

import json
from pathlib import Path

import pytest

from bakikhata.infrastructure.ollama.response_cache import (
    CachedChat,
    RunAborted,
    Stored,
    read_header,
)
from tests.infrastructure.ollama.scripted_chat import ScriptedChat, reply
from tests.infrastructure.ollama.test_response_cache import _cache, make_body


def test_header_mismatch_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    _cache(path, "A")
    with pytest.raises(ValueError, match="digest"):
        _cache(path, "B")


def test_read_header(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    _cache(path, "A")
    assert read_header(path) == ("qwen3:4b-instruct", "A")


def _line(**fields: object) -> str:
    base = {
        "kind": "reply", "key": "k1", "outcome": "reply", "content": "c",
        "model_ms": 1.0, "prompt_tokens": 1, "output_tokens": 1, "load_ms": 0.0,
    }  # fmt: skip
    return json.dumps({**base, **fields}) + "\n"


def _without(name: str) -> str:
    return json.dumps({k: v for k, v in json.loads(_line()).items() if k != name}) + "\n"


BAD_TAILS = {
    "missing_key": (_without("load_ms"), 2),
    "duplicate_key": (_line() + _line(), 3),
    "torn_tail": (_line().rstrip("\n"), 2),
}


@pytest.mark.parametrize("name", BAD_TAILS)
def test_bad_lines_name_their_number(tmp_path: Path, name: str) -> None:
    path = tmp_path / "c.jsonl"
    _cache(path)
    tail, number = BAD_TAILS[name]
    with path.open("a", encoding="utf-8") as handle:
        handle.write(tail)
    with pytest.raises(ValueError, match=f"line {number}"):
        _cache(path)


def test_file_keeps_bangla_and_no_message_text(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    body = make_body("SECRET-SENTENCE")
    CachedChat(_cache(path), ScriptedChat(reply('{"customer_text": "সেলিনা"}'))).chat(body, 8.0)
    text = path.read_text(encoding="utf-8")
    assert "সেলিনা" in text and "SECRET-SENTENCE" not in text


def test_put_refuses_a_repeated_key(tmp_path: Path) -> None:
    cache = _cache(tmp_path / "c.jsonl")
    cache.put("k", Stored("timeout", None, 1.0))
    with pytest.raises(ValueError, match="already"):
        cache.put("k", Stored("timeout", None, 1.0))


def test_garbage_line_aborts_naming_the_line(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    _cache(path)
    with path.open("a", encoding="utf-8") as handle:
        handle.write("{oops\n")
    with pytest.raises(RunAborted, match="line 2"):
        _cache(path)


def test_directory_as_cache_path_aborts(tmp_path: Path) -> None:
    with pytest.raises(RunAborted, match="cache file"):
        _cache(tmp_path)


def test_put_to_a_vanished_folder_aborts(tmp_path: Path) -> None:
    folder = tmp_path / "gone"
    folder.mkdir()
    cache = _cache(folder / "c.jsonl")
    (folder / "c.jsonl").unlink()
    folder.rmdir()
    with pytest.raises(RunAborted, match="cache file"):
        cache.put("k", Stored("timeout", None, 1.0))


def test_read_header_of_a_missing_file_aborts(tmp_path: Path) -> None:
    with pytest.raises(RunAborted, match="cache file") as caught:
        read_header(tmp_path / "none.jsonl")
    assert isinstance(caught.value.__cause__, OSError)


def test_zero_byte_file_is_an_empty_cache(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    path.write_bytes(b"")
    cache = _cache(path)
    cache.put("k", Stored("timeout", None, 1.0))
    assert _cache(path).get("k") == Stored("timeout", None, 1.0)


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("model_ms", None), ("model_ms", "x"), ("model_ms", -1), ("model_ms", True),
        ("prompt_tokens", "x"), ("prompt_tokens", -1), ("prompt_tokens", 1.5),
        ("output_tokens", "x"), ("output_tokens", -1), ("load_ms", "x"), ("load_ms", -1),
    ],
)  # fmt: skip
def test_wrong_typed_field_is_a_malformed_line(tmp_path: Path, field: str, bad: object) -> None:
    path = tmp_path / "c.jsonl"
    _cache(path)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(_line(**{field: bad}))
    with pytest.raises(ValueError, match="line 2"):
        _cache(path)

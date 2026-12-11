"""A trace record carries the turn id its reply returned; the message text is opt-in."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bakikhata.interface.api.app import create_app
from bakikhata.interface.api.composition import build_parts, serve
from tests.interface.api.test_composition import _env

SENTENCE = "করিমের ৫০০ টাকা বাকি"
WITH_PHONE = "করিমের ৫০০ টাকা বাকি 01712345678"


def _post(tmp_path: Path, text: str, **more: str) -> tuple[dict[str, object], dict[str, object]]:
    parts = build_parts(_env(tmp_path, **more))
    parts.board.mark_ready("llm")
    client = TestClient(create_app(parts))
    reply = client.post("/api/messages", json={"text": text})
    assert reply.status_code == 200, reply.text
    records = client.get("/api/traces").json()["records"]
    assert len(records) == 1
    return reply.json(), records[0]


def test_trace_record_carries_the_turn_the_reply_returned(tmp_path: Path) -> None:
    reply, record = _post(tmp_path, SENTENCE)
    assert record["turn"] == reply["turn"]


def test_text_is_off_by_default_and_never_reaches_the_file(tmp_path: Path) -> None:
    _, record = _post(tmp_path, SENTENCE)
    assert record["text"] is None
    assert record["text_chars"] == len(SENTENCE)
    assert SENTENCE not in (tmp_path / "traces.jsonl").read_text(encoding="utf-8")


def test_text_on_exposes_the_message_with_the_phone_masked(tmp_path: Path) -> None:
    _, record = _post(tmp_path, WITH_PHONE, BAKIKHATA_TRACE_TEXT="on")
    assert record["text"] == f"{SENTENCE} <phone>"
    assert "01712345678" not in (tmp_path / "traces.jsonl").read_text(encoding="utf-8")


def test_text_on_is_capped_at_200_characters(tmp_path: Path) -> None:
    _, record = _post(tmp_path, SENTENCE + " ক" * 135, BAKIKHATA_TRACE_TEXT="on")
    assert isinstance(record["text"], str)
    assert len(record["text"]) == 200


def test_bad_trace_text_setting_refuses(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in _env(tmp_path, BAKIKHATA_TRACE_TEXT="maybe").items():
        monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit, match="BAKIKHATA_TRACE_TEXT must be on or off"):
        serve()

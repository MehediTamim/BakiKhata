"""build_parts and serve: env into adapters, refusals as SystemExit. No model runs."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bakikhata.application.errors import ModelUnavailable
from bakikhata.application.ports import Attempt
from bakikhata.domain.conversation import replies_edge
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.khata.chain import canonical
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.language.normalize import normalize
from bakikhata.infrastructure.runtime.health import Readiness
from bakikhata.interface.api.app import create_app
from bakikhata.interface.api.composition import build_parts, serve
from bakikhata.interface.api.warm_up import warm_up
from tests.domain.khata.builders import credit

ROSTER = Path(__file__).resolve().parents[3] / "eval" / "cases" / "shop.json"
DEAD_OLLAMA = "http://127.0.0.1:9"  # nothing listens: connection refused at once


def _env(tmp_path: Path, **more: str) -> dict[str, str]:
    return {
        "BAKIKHATA_KHATA": str(tmp_path / "khata.jsonl"),
        "BAKIKHATA_ROSTER": str(ROSTER),
        "BAKIKHATA_TRACES": str(tmp_path / "traces.jsonl"),
        "BAKIKHATA_VOICE": "off",
        "BAKIKHATA_OLLAMA_URL": DEAD_OLLAMA,
        **more,
    }


def _write_khata(tmp_path: Path, *, break_line: bool = False, tail: bytes = b"") -> Path:
    khata, _ = credit(Khata(), "d1", 100)
    khata, _ = credit(khata, "d2", 200)
    khata, _ = credit(khata, "d3", 50)
    rows = [canonical(line) for line in khata.lines]
    if break_line:
        rows[1] = rows[1].replace('"amount":200', '"amount":999')
    path = tmp_path / "khata.jsonl"
    path.write_bytes("".join(f"{r}\n" for r in rows).encode() + tail)
    return path


def test_one_zone_object_for_clock_and_shop(tmp_path: Path) -> None:
    shop = build_parts(_env(tmp_path)).shop
    assert shop.clock.now().tzinfo is shop.tz
    assert str(shop.tz) == "Asia/Dhaka"


def test_voice_off_marks_speech_offline_with_no_step(tmp_path: Path) -> None:
    parts = build_parts(_env(tmp_path))
    assert [s.name for s in parts.warm_steps] == ["llm"]
    speech = next(c for c in parts.board.snapshot() if c.name == "speech")
    assert (speech.readiness, speech.hint) == (Readiness.OFFLINE, "voice off (BAKIKHATA_VOICE)")


def test_voice_on_adds_a_speech_step_after_llm(tmp_path: Path) -> None:
    parts = build_parts(_env(tmp_path, BAKIKHATA_VOICE="on"))
    assert [s.name for s in parts.warm_steps] == ["llm", "speech"]


def test_voice_is_on_by_default(tmp_path: Path) -> None:
    env = _env(tmp_path)
    del env["BAKIKHATA_VOICE"]
    assert [s.name for s in build_parts(env).warm_steps] == ["llm", "speech"]


def test_missing_whisper_folder_hint_names_the_path(tmp_path: Path) -> None:
    env = _env(tmp_path, BAKIKHATA_VOICE="on", BAKIKHATA_WHISPER_DIR=str(tmp_path / "nope"))
    parts = build_parts(env)
    speech_only = tuple(s for s in parts.warm_steps if s.name == "speech")
    warm_up(speech_only, parts.lock, parts.board)
    speech = next(c for c in parts.board.snapshot() if c.name == "speech")
    assert speech.readiness is Readiness.OFFLINE
    assert "nope" in (speech.hint or "")


def test_llm_warm_up_with_no_ollama_leaves_the_serve_hint(tmp_path: Path) -> None:
    parts = build_parts(_env(tmp_path))
    warm_up(parts.warm_steps, parts.lock, parts.board)
    llm = next(c for c in parts.board.snapshot() if c.name == "llm")
    assert (llm.readiness, llm.hint) == (Readiness.OFFLINE, "ollama serve")


def test_three_outages_open_the_breaker_and_the_board_shows_it(tmp_path: Path) -> None:
    parts = build_parts(_env(tmp_path))
    parts.board.mark_ready("llm")
    for _ in range(3):
        with pytest.raises(ModelUnavailable):
            parts.shop.model.read_intent("x", Attempt.FIRST)
    llm = next(c for c in parts.board.snapshot() if c.name == "llm")
    assert llm.readiness is Readiness.OFFLINE
    assert "breaker open" in (llm.hint or "")


def test_serve_refuses_a_broken_khata_naming_the_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_khata(tmp_path, break_line=True)
    for key, value in _env(tmp_path).items():
        monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit) as refusal:
        serve()
    assert replies_edge.KHATA_DAMAGED in str(refusal.value)
    assert "line 2" in str(refusal.value)


def test_serve_refuses_an_unreadable_khata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _env(tmp_path, BAKIKHATA_KHATA=str(tmp_path))  # a directory
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit) as refusal:
        serve()
    assert replies_edge.KHATA_UNREADABLE in str(refusal.value)


def test_serve_refuses_a_bad_roster(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bad = tmp_path / "roster.json"
    bad.write_text("not json", encoding="utf-8")
    for key, value in _env(tmp_path, BAKIKHATA_ROSTER=str(bad)).items():
        monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit) as refusal:
        serve()
    assert "roster" in str(refusal.value)


def test_bad_voice_setting_refuses(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in _env(tmp_path, BAKIKHATA_VOICE="maybe").items():
        monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit, match="BAKIKHATA_VOICE must be on or off"):
        serve()


def test_serve_returns_the_app_for_a_good_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key, value in _env(tmp_path).items():
        monkeypatch.setenv(key, value)
    assert serve().title == "FastAPI"


def test_torn_tail_at_startup_reaches_the_khata_route(tmp_path: Path) -> None:
    _write_khata(tmp_path, tail=b'{"amount":5')
    with TestClient(create_app(build_parts(_env(tmp_path)))) as client:
        body = client.get("/api/khata").json()
    assert body["notice"]
    assert body["last_line_id"] == body["lines"][0]["id"]


def test_traces_read_the_trace_file_turn_records_only(tmp_path: Path) -> None:
    parts = build_parts(_env(tmp_path))
    assert parts.traces(10) == ()  # no file yet
    lines = [
        '{"trace_id":"a","kind":"llm.warm_up","started_at":"2026-12-11T12:00:00+06:00",'
        '"total_ms":1,"fields":{},"spans":[]}',
        '{"trace_id":"b","kind":"messages","started_at":"2026-12-11T12:00:01+06:00",'
        '"total_ms":2,"fields":{"outcome":"do"},"spans":[]}',
        "{torn",
    ]
    (tmp_path / "traces.jsonl").write_text("\n".join(lines), encoding="utf-8")
    assert [r.trace_id for r in parts.traces(10)] == ["b"]


def test_rules_answer_live_without_the_model_even_when_the_breaker_is_open(tmp_path: Path) -> None:
    parts = build_parts(_env(tmp_path))
    for _ in range(3):
        with pytest.raises(ModelUnavailable):
            parts.shop.model.read_intent("x", Attempt.FIRST)
    proposal = parts.shop.model.read_intent(normalize("করিম ভাই ৫০০ টাকার বাকি নিল"), Attempt.FIRST)
    assert (proposal.intent, proposal.customer_text, proposal.tier) == (
        Intent.ADD_CREDIT, "করিম ভাই", Tier.RULES,
    )  # fmt: skip

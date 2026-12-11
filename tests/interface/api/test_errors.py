"""error_reply: every exception to one status, kind and Bangla text; nothing leaks."""

import pytest
from fastapi import APIRouter

from bakikhata.application.errors import (
    AudioRejected,
    KhataConflict,
    KhataCorrupted,
    KhataReadFailed,
    KhataWriteFailed,
    ModelBusy,
    SpeechUnavailable,
)
from bakikhata.domain.conversation import replies, replies_changes, replies_edge
from bakikhata.infrastructure.runtime.health import Readiness
from bakikhata.interface.api.conversation import StaleTap
from bakikhata.interface.api.edge import EdgeRejected
from bakikhata.interface.api.errors import error_reply
from bakikhata.interface.api.rate_limit import RateLimited
from bakikhata.interface.api.warm_up import NotReady
from tests.fakes.turn_sink import RecordingSink
from tests.interface.api.clients import client_for

ROWS = [
    (ModelBusy(), 503, "busy", replies.PLEASE_WAIT, None),
    (NotReady("llm", Readiness.WARMING), 503, "warming", replies.PLEASE_WAIT, None),
    (NotReady("speech", Readiness.OFFLINE), 503, "voice_off", replies_edge.VOICE_OFF, None),
    (SpeechUnavailable("no ffmpeg"), 503, "voice_off", replies_edge.VOICE_OFF, None),
    (StaleTap(), 409, "stale_tap", replies_edge.STALE_TAP, None),
    (RateLimited(), 429, "slow_down", replies_edge.SLOW_DOWN, None),
    (EdgeRejected("text_empty"), 422, "text_empty", replies_edge.TEXT_EMPTY, None),
    (EdgeRejected("text_too_long"), 422, "text_too_long", replies_edge.TEXT_TOO_LONG, None),
    (AudioRejected("too_long"), 422, "audio_rejected", replies.RERECORD, "too_long"),
    (KhataWriteFailed("x"), 500, "write_failed", replies_changes.WRITE_FAILED, None),
    (KhataConflict("x"), 500, "write_failed", replies_changes.WRITE_FAILED, None),
    (KhataCorrupted(7, "chain"), 500, "khata_damaged", replies_edge.KHATA_DAMAGED, "line 7"),
    (KhataReadFailed("/secret"), 500, "khata_unreadable", replies_edge.KHATA_UNREADABLE, None),
    (RuntimeError("/secret/path"), 500, "internal", replies_edge.SOMETHING_WRONG, None),
]


@pytest.mark.parametrize("row", ROWS)
def test_error_reply_table(row: tuple[Exception, int, str, str, str | None]) -> None:
    error, *expected = row
    code, body = error_reply(error)
    assert [code, body.error, body.text, body.detail] == expected


def _router(error: Exception | None) -> APIRouter:
    router = APIRouter()

    @router.post("/api/messages")
    def messages() -> dict[str, str]:
        if error is not None:
            raise error
        return {}

    @router.post("/api/other")
    def other() -> None:
        raise ModelBusy

    return router


def test_unknown_error_is_internal_and_hides_its_message() -> None:
    response = client_for(_router(RuntimeError("/secret/path")), RecordingSink()).post(
        "/api/messages"
    )
    assert response.status_code == 500
    assert response.json()["error"] == "internal"
    assert "/secret/path" not in response.text


def test_error_turn_is_recorded_for_message_routes() -> None:
    sink = RecordingSink()
    client = client_for(_router(ModelBusy()), sink)
    assert client.post("/api/messages").status_code == 503
    assert [(r.route, r.outcome, r.elapsed_ms) for r in sink.records] == [("messages", "busy", 0)]
    client.post("/api/other")
    assert len(sink.records) == 1  # other paths are not turns


def test_request_validation_error_is_a_bad_request() -> None:
    router = APIRouter()

    @router.post("/api/voice")
    def voice(n: int) -> None: ...

    sink = RecordingSink()
    response = client_for(router, sink).post("/api/voice?n=x")
    assert response.status_code == 422
    assert response.json() == {
        "error": "bad_request",
        "text": replies_edge.BAD_REQUEST,
        "detail": None,
    }
    assert [r.outcome for r in sink.records] == ["bad_request"]

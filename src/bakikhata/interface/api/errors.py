"""The one place that turns an exception into an HTTP status, an error kind and a Bangla text.
No exception text reaches the body: a path or a line number might be in it."""

from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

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
from bakikhata.interface.api.rate_limit import RateLimited
from bakikhata.interface.api.schemas import ErrorOut
from bakikhata.interface.api.turns import TurnRecord, TurnSink, was_recorded
from bakikhata.interface.api.warm_up import NotReady

_EDGE_TEXTS = {
    "text_empty": replies_edge.TEXT_EMPTY,
    "text_too_long": replies_edge.TEXT_TOO_LONG,
}
_TURN_ROUTES: dict[str, Literal["messages", "voice"]] = {
    "/api/messages": "messages",
    "/api/voice": "voice",
}
_Row = tuple[int, str, str]


def _out(error: str, text: str, detail: str | None = None) -> ErrorOut:
    return ErrorOut(error=error, text=text, detail=detail)


def _not_ready(error: NotReady) -> tuple[int, ErrorOut]:
    if error.readiness is Readiness.WARMING:
        return 503, _out("warming", replies.PLEASE_WAIT)
    return 503, _out("voice_off", replies_edge.VOICE_OFF)


_FIXED: tuple[tuple[type[Exception], _Row], ...] = (
    (ModelBusy, (503, "busy", replies.PLEASE_WAIT)),
    (SpeechUnavailable, (503, "voice_off", replies_edge.VOICE_OFF)),
    (RateLimited, (429, "slow_down", replies_edge.SLOW_DOWN)),
    (StaleTap, (409, "stale_tap", replies_edge.STALE_TAP)),
    (RequestValidationError, (422, "bad_request", replies_edge.BAD_REQUEST)),
    (KhataWriteFailed, (500, "write_failed", replies_changes.WRITE_FAILED)),
    (KhataConflict, (500, "write_failed", replies_changes.WRITE_FAILED)),
    (KhataReadFailed, (500, "khata_unreadable", replies_edge.KHATA_UNREADABLE)),
)
_HANDLED: tuple[type[Exception], ...] = (
    *(cls for cls, _ in _FIXED),
    NotReady,
    EdgeRejected,
    AudioRejected,
    KhataCorrupted,
    Exception,
)


def error_reply(error: Exception) -> tuple[int, ErrorOut]:
    for cls, (status, kind, text) in _FIXED:
        if isinstance(error, cls):
            return status, _out(kind, text)
    if isinstance(error, NotReady):
        return _not_ready(error)
    if isinstance(error, EdgeRejected):
        return 422, _out(error.reason, _EDGE_TEXTS[error.reason])
    if isinstance(error, AudioRejected):
        return 422, _out("audio_rejected", replies.RERECORD, error.reason)
    if isinstance(error, KhataCorrupted):
        detail = f"line {error.line_number}"
        return 500, _out("khata_damaged", replies_edge.KHATA_DAMAGED, detail)
    return 500, _out("internal", replies_edge.SOMETHING_WRONG)


def install_error_replies(app: FastAPI, sink: TurnSink) -> None:
    async def reply(request: Request, error: Exception) -> JSONResponse:
        status, body = error_reply(error)
        route = _TURN_ROUTES.get(request.url.path)
        if route is not None and not was_recorded(error):
            sink(TurnRecord(route, body.error, 0))
        return JSONResponse(body.model_dump(), status_code=status)

    for error_class in _HANDLED:
        app.add_exception_handler(error_class, reply)

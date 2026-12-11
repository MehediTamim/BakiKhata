"""read_audio: the size cap is enforced before and while the body is read."""

import asyncio
from collections.abc import MutableMapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from bakikhata.interface.api.audio_body import read_audio
from bakikhata.interface.api.errors import install_error_replies

CAP = 1_000
CHUNK = 64 * 1024


def _client() -> TestClient:
    app = FastAPI()

    @app.post("/api/voice")
    async def size(request: Request) -> int:
        return len(await read_audio(request, CAP))

    install_error_replies(app, lambda _record: None)
    return TestClient(app, raise_server_exceptions=False)


def test_body_under_the_cap_is_returned_whole() -> None:
    assert _client().post("/api/voice", content=b"a" * CAP).json() == CAP


def test_declared_length_over_the_cap_is_rejected_before_reading() -> None:
    response = _client().post("/api/voice", content=b"a" * (CAP + 1))
    assert response.status_code == 422
    assert response.json()["error"] == "audio_rejected"
    assert response.json()["detail"] == "too_large"


def test_chunked_body_over_the_cap_is_rejected_while_streaming() -> None:
    """Drives the ASGI app directly: TestClient would send the whole body up front."""
    app: Any = _client().app
    sent = 0
    sent_messages: list[MutableMapping[str, Any]] = []

    async def receive() -> MutableMapping[str, Any]:
        nonlocal sent
        sent += CHUNK
        return {"type": "http.request", "body": b"a" * CHUNK, "more_body": sent < 3_000_000}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent_messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": "/api/voice",
        "raw_path": b"/api/voice",
        "query_string": b"",
        "headers": [],  # no Content-Length: a chunked upload
        "server": ("test", 80),
        "client": ("test", 1),
        "scheme": "http",
    }
    asyncio.run(app(scope, receive, send))
    start = next(m for m in sent_messages if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in sent_messages)
    assert start["status"] == 422
    assert b"too_large" in body
    assert sent <= CAP + CHUNK

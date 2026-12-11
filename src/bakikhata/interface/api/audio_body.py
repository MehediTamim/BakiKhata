"""Reads a voice upload without ever buffering more than the cap."""

from fastapi import Request

from bakikhata.application.errors import AudioRejected


async def read_audio(request: Request, max_bytes: int) -> bytes:
    declared = _declared_length(request)
    if declared is not None and declared > max_bytes:
        raise AudioRejected("too_large")
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > max_bytes:
            raise AudioRejected("too_large")
    return bytes(body)


def _declared_length(request: Request) -> int | None:
    try:
        return int(request.headers["content-length"])
    except (KeyError, ValueError):
        return None  # absent or malformed: the streaming check still applies

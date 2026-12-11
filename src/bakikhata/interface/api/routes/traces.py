"""GET /api/traces: the newest turn records and a summary over them. Read-only."""

from collections.abc import Callable, Sequence
from typing import Final

from fastapi import APIRouter

from bakikhata.application.ports import TraceRecord
from bakikhata.interface.api.schemas import TracesOut
from bakikhata.interface.api.trace_view import trace_out

DEFAULT_LIMIT: Final = 50
MAX_LIMIT: Final = 500


def trace_routes(read: Callable[[int], Sequence[TraceRecord]]) -> APIRouter:
    """`read(limit)` returns the newest `limit` turn records, newest first."""
    router = APIRouter()

    @router.get("/api/traces")
    def traces(limit: str = str(DEFAULT_LIMIT)) -> TracesOut:
        return trace_out(read(_clamped(limit)))

    return router


def _clamped(raw: str) -> int:
    try:
        return min(max(int(raw), 1), MAX_LIMIT)
    except ValueError:
        return DEFAULT_LIMIT

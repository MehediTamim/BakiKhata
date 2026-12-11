"""GET /api/traces: the newest turn records and their summary, read-only."""

from collections.abc import Sequence
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from bakikhata.application.ports import TraceRecord
from bakikhata.interface.api.routes.traces import MAX_LIMIT, trace_routes

T0 = datetime(2026, 12, 11, 12, 0, tzinfo=timezone(timedelta(hours=6)))


def _client(records: Sequence[TraceRecord], asked: list[int]) -> TestClient:
    def read(limit: int) -> Sequence[TraceRecord]:
        asked.append(limit)
        return records[:limit]

    app = FastAPI()
    app.include_router(trace_routes(read))
    return TestClient(app)


def _record(outcome: str) -> TraceRecord:
    return TraceRecord("i", "messages", T0, 5.0, {"outcome": outcome}, ())


def test_returns_records_and_summary() -> None:
    asked: list[int] = []
    body = _client([_record("do"), _record("ask")], asked).get("/api/traces").json()
    assert [r["outcome"] for r in body["records"]] == ["do", "ask"]
    assert body["summary"]["count"] == 2
    assert set(body) == {"records", "summary"}
    assert asked == [50]


def test_limit_is_passed_and_clamped() -> None:
    asked: list[int] = []
    client = _client([], asked)
    client.get("/api/traces?limit=7")
    client.get("/api/traces?limit=0")
    client.get("/api/traces?limit=99999")
    assert asked == [7, 1, MAX_LIMIT]


def test_a_non_numeric_limit_uses_the_default() -> None:
    asked: list[int] = []
    assert _client([], asked).get("/api/traces?limit=abc").status_code == 200
    assert asked == [50]

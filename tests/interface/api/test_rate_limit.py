"""The rate limit on the two POST routes: a burst of 10, then 429 SLOW_DOWN. GETs are free."""

import threading
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient

from bakikhata.domain.conversation import replies_edge
from bakikhata.domain.settings import RateLimitSettings
from bakikhata.infrastructure.runtime.token_bucket import TokenBucket
from bakikhata.interface.api.errors import install_error_replies
from bakikhata.interface.api.rate_limit import rate_limited
from tests.fakes.clock import FixedClock
from tests.fakes.turn_sink import RecordingSink


def _client(capacity: int = 10) -> TestClient:
    clock = FixedClock(datetime(2026, 12, 11, 9, 0, tzinfo=UTC))
    bucket = TokenBucket(RateLimitSettings(capacity, 1.0), clock)
    posts = APIRouter(dependencies=[Depends(rate_limited(bucket))])

    @posts.post("/api/messages")
    def post_message() -> dict[str, str]:
        return {}

    gets = APIRouter()

    @gets.get("/api/health")
    def health() -> dict[str, str]:
        return {}

    app = FastAPI()
    app.include_router(posts)
    app.include_router(gets)
    install_error_replies(app, RecordingSink())
    return TestClient(app, raise_server_exceptions=False)


def test_eleventh_post_in_a_burst_is_429_slow_down() -> None:
    client = _client()
    assert [client.post("/api/messages").status_code for _ in range(10)] == [200] * 10
    response = client.post("/api/messages")
    assert response.status_code == 429
    assert response.json() == {
        "error": "slow_down",
        "text": replies_edge.SLOW_DOWN,
        "detail": None,
    }


def test_get_routes_are_not_rate_limited() -> None:
    client = _client(capacity=1)
    assert client.post("/api/messages").status_code == 200
    assert [client.get("/api/health").status_code for _ in range(20)] == [200] * 20


def test_concurrent_takes_never_hand_out_more_than_the_capacity() -> None:
    clock = FixedClock(datetime(2026, 12, 11, 9, 0, tzinfo=UTC))
    check = rate_limited(TokenBucket(RateLimitSettings(50, 1.0), clock))
    allowed: list[bool] = []

    def hammer() -> None:
        for _ in range(25):
            try:
                check()
                allowed.append(True)
            except Exception:
                allowed.append(False)

    threads = [threading.Thread(target=hammer) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert allowed.count(True) == 50

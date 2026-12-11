from datetime import UTC, datetime

import pytest

from bakikhata.domain.settings import RateLimitSettings
from bakikhata.infrastructure.runtime.token_bucket import TokenBucket
from tests.fakes.clock import FixedClock


def _bucket() -> tuple[TokenBucket, FixedClock]:
    clock = FixedClock(datetime(2026, 12, 11, 9, 0, tzinfo=UTC))
    return TokenBucket(RateLimitSettings(capacity=10, refill_per_s=1.0), clock), clock


def _drain(bucket: TokenBucket) -> int:
    count = 0
    while bucket.take():
        count += 1
    return count


def test_bucket_allows_a_burst_then_refuses() -> None:
    bucket, _ = _bucket()
    assert [bucket.take() for _ in range(10)] == [True] * 10
    assert bucket.take() is False


def test_bucket_refills_with_time_up_to_capacity() -> None:
    bucket, clock = _bucket()
    _drain(bucket)
    clock.advance(3)
    assert _drain(bucket) == 3
    clock.advance(1000)
    assert _drain(bucket) == 10


@pytest.mark.parametrize(
    "settings",
    [RateLimitSettings(capacity=0), RateLimitSettings(refill_per_s=0.0)],
    ids=["no-capacity", "no-refill"],
)
def test_bucket_rejects_bad_settings(settings: RateLimitSettings) -> None:
    clock = FixedClock(datetime(2026, 12, 11, 9, 0, tzinfo=UTC))
    with pytest.raises(ValueError):
        TokenBucket(settings, clock)

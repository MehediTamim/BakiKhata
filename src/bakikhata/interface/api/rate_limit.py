"""One token bucket for the two POST routes; a refusal is 429 SLOW_DOWN."""

import threading
from collections.abc import Callable

from bakikhata.infrastructure.runtime.token_bucket import TokenBucket


class RateLimited(Exception):  # noqa: N818 - name fixed by the API contract
    """The bucket is empty; the request did nothing."""


def rate_limited(bucket: TokenBucket) -> Callable[[], None]:
    """A FastAPI dependency. The bucket has no lock of its own and routes run on threads."""
    lock = threading.Lock()

    def check() -> None:
        with lock:
            allowed = bucket.take()
        if not allowed:
            raise RateLimited

    return check

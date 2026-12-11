"""A token bucket: a burst up to capacity, then a steady refill per second.
No lock: one route calls take() per request, under ModelLock."""

from bakikhata.application.ports import Clock
from bakikhata.domain.settings import RateLimitSettings


class TokenBucket:
    def __init__(self, settings: RateLimitSettings, clock: Clock) -> None:
        if settings.capacity < 1:
            raise ValueError("capacity must be at least 1")
        if settings.refill_per_s <= 0:
            raise ValueError("refill_per_s must be positive")
        self._settings = settings
        self._clock = clock
        self._tokens = float(settings.capacity)
        self._last = clock.now()

    def take(self) -> bool:
        self._refill()
        if self._tokens < 1:
            return False
        self._tokens -= 1
        return True

    def _refill(self) -> None:
        now = self._clock.now()
        elapsed = (now - self._last).total_seconds()
        self._last = now
        earned = self._tokens + max(elapsed, 0.0) * self._settings.refill_per_s
        self._tokens = min(float(self._settings.capacity), earned)

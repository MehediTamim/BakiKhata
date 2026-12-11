"""A circuit breaker: closed, open after N failures in a row, one probe after the cooldown.
No lock: every model call already runs under ModelLock."""

from enum import Enum

from bakikhata.application.ports import Clock
from bakikhata.domain.settings import BreakerSettings


class BreakerState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(self, settings: BreakerSettings, clock: Clock) -> None:
        self._settings = settings
        self._clock = clock
        self._state = BreakerState.CLOSED
        self._failures = 0
        self._opened_at = clock.now()

    @property
    def state(self) -> BreakerState:
        return self._state

    def allow(self) -> bool:
        if self._state is BreakerState.CLOSED:
            return True
        if self._state is BreakerState.HALF_OPEN:
            return False
        waited = (self._clock.now() - self._opened_at).total_seconds()
        if waited < self._settings.cooldown_s:
            return False
        self._state = BreakerState.HALF_OPEN
        return True

    def succeeded(self) -> None:
        self._state = BreakerState.CLOSED
        self._failures = 0

    def failed(self) -> None:
        self._failures += 1
        if self._state is BreakerState.HALF_OPEN or self._failures >= self._settings.failures:
            self._state = BreakerState.OPEN
            self._opened_at = self._clock.now()

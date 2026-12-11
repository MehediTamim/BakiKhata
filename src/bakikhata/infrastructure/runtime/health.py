"""A thread-safe board of each component's readiness.
Warm-up runs in a background thread and marks components as it goes."""

import threading
from dataclasses import dataclass
from enum import Enum


class Readiness(Enum):
    WARMING = "warming"
    READY = "ready"
    OFFLINE = "offline"


@dataclass(frozen=True, slots=True)
class ComponentHealth:
    name: str
    readiness: Readiness
    hint: str | None


class HealthBoard:
    """Each named component's readiness; every call takes one lock, so threads may share it."""

    def __init__(self, names: tuple[str, ...]) -> None:
        self._lock = threading.Lock()
        self._items = {n: ComponentHealth(n, Readiness.WARMING, None) for n in names}

    def mark_ready(self, name: str) -> None:
        self._set(name, Readiness.READY, None)

    def mark_offline(self, name: str, hint: str) -> None:
        self._set(name, Readiness.OFFLINE, hint)

    def readiness(self, name: str) -> Readiness:
        with self._lock:
            return self._items[name].readiness

    def snapshot(self) -> tuple[ComponentHealth, ...]:
        with self._lock:
            return tuple(self._items.values())

    def _set(self, name: str, readiness: Readiness, hint: str | None) -> None:
        with self._lock:
            if name not in self._items:
                raise KeyError(name)
            self._items[name] = ComponentHealth(name, readiness, hint)

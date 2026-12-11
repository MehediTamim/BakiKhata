"""One lock for Whisper and the LLM so they never run at the same moment.
A second caller is refused at once, never queued."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from bakikhata.application.errors import ModelBusy


class ModelLock:
    """A non-blocking model lock; hold() is not reentrant, so a nested hold() raises ModelBusy."""

    def __init__(self) -> None:
        self._lock = threading.Lock()

    @contextmanager
    def hold(self) -> Iterator[None]:
        if not self._lock.acquire(blocking=False):
            raise ModelBusy
        try:
            yield
        finally:
            self._lock.release()

"""The model lock refuses a second caller at once and always releases.
It guards Whisper and the LLM so they never run together."""

import threading
import time

import pytest

from bakikhata.application.errors import ModelBusy
from bakikhata.infrastructure.runtime.model_lock import ModelLock


def test_second_hold_while_held_raises_busy_at_once() -> None:
    lock = ModelLock()
    outcome: list[tuple[type[BaseException] | None, float]] = []

    def second() -> None:
        started = time.monotonic()
        try:
            with lock.hold():
                outcome.append((None, time.monotonic() - started))
        except ModelBusy:
            outcome.append((ModelBusy, time.monotonic() - started))

    with lock.hold():
        worker = threading.Thread(target=second)
        worker.start()
        worker.join(timeout=2)

    assert not worker.is_alive()
    assert outcome
    assert outcome[0][0] is ModelBusy
    assert outcome[0][1] < 0.1


def test_lock_is_free_after_the_body_finishes() -> None:
    lock = ModelLock()
    with lock.hold():
        pass
    with lock.hold():
        pass


def test_exception_inside_body_releases_the_lock() -> None:
    lock = ModelLock()
    with pytest.raises(RuntimeError), lock.hold():
        raise RuntimeError("model crashed")
    with lock.hold():
        pass

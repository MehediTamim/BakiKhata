import threading
import time
from collections.abc import Callable

import pytest

from bakikhata.application.errors import ModelBusy, SpeechUnavailable
from bakikhata.infrastructure.runtime.health import HealthBoard, Readiness
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.warm_up import (
    NotReady,
    WarmStep,
    require_ready,
    require_warm,
    start_warm_up,
    warm_up,
)


def _noop() -> None:
    return None


def _raiser(error: Exception) -> Callable[[], None]:
    def run() -> None:
        raise error

    return run


def _setup() -> tuple[ModelLock, HealthBoard]:
    return ModelLock(), HealthBoard(("llm", "speech"))


def test_successful_steps_mark_ready_in_order() -> None:
    lock, board = _setup()
    calls: list[str] = []
    steps = [
        WarmStep("llm", lambda: calls.append("llm"), ()),
        WarmStep("speech", lambda: calls.append("speech"), ()),
    ]
    warm_up(steps, lock, board)
    assert calls == ["llm", "speech"]
    assert [c.readiness for c in board.snapshot()] == [Readiness.READY] * 2


def test_declared_failure_marks_offline_with_its_message() -> None:
    lock, board = _setup()
    ran: list[str] = []
    message = "Whisper model folder not found: /x/nope"
    steps = [
        WarmStep("llm", _raiser(SpeechUnavailable(message)), (SpeechUnavailable,)),
        WarmStep("speech", lambda: ran.append("speech"), ()),
    ]
    warm_up(steps, lock, board)
    first, second = board.snapshot()
    assert (first.readiness, first.hint) == (Readiness.OFFLINE, message)
    assert second.readiness is Readiness.READY
    assert ran == ["speech"]


def test_tag_missing_hint_is_kept() -> None:
    lock, board = _setup()
    hint = "ollama pull qwen3:4b-instruct"
    warm_up([WarmStep("llm", _raiser(RuntimeError(hint)), (RuntimeError,))], lock, board)
    assert board.snapshot()[0].hint == hint


def test_unexpected_error_marks_offline_finishes_then_raises() -> None:
    lock, board = _setup()
    steps = [WarmStep("llm", _raiser(KeyError("k")), ()), WarmStep("speech", _noop, ())]
    with pytest.raises(KeyError):
        warm_up(steps, lock, board)
    first, second = board.snapshot()
    assert (first.readiness, first.hint) == (Readiness.OFFLINE, "unexpected KeyError")
    assert second.readiness is Readiness.READY


def test_steps_run_one_at_a_time_under_the_model_lock() -> None:
    lock, board = _setup()
    probes: list[bool] = []

    def probe() -> None:
        try:
            with lock.hold():
                probes.append(False)
        except ModelBusy:
            probes.append(True)

    warm_up([WarmStep("llm", probe, ()), WarmStep("speech", probe, ())], lock, board)
    assert probes == [True, True]


def test_busy_lock_is_retried_not_skipped() -> None:
    lock, board = _setup()
    held, release = threading.Event(), threading.Event()
    runs: list[int] = []

    def holder() -> None:
        with lock.hold():
            held.set()
            release.wait(timeout=5)

    other = threading.Thread(target=holder)
    other.start()
    assert held.wait(timeout=5)
    worker = threading.Thread(
        target=warm_up,
        args=([WarmStep("llm", lambda: runs.append(1), ())], lock, board, 0.01),
    )
    worker.start()
    time.sleep(0.05)
    assert runs == []
    release.set()
    worker.join(timeout=5)
    other.join(timeout=5)
    assert runs == [1]
    assert board.readiness("llm") is Readiness.READY


def test_start_warm_up_returns_a_started_daemon() -> None:
    lock, board = _setup()
    thread = start_warm_up([WarmStep("llm", _noop, ())], lock, board)
    thread.join(timeout=5)
    assert (thread.name, thread.daemon) == ("warm-up", True)
    assert board.readiness("llm") is Readiness.READY


@pytest.mark.parametrize(
    ("state", "warm_raises", "ready_raises"),
    [
        (Readiness.WARMING, True, True),
        (Readiness.READY, False, False),
        (Readiness.OFFLINE, False, True),
    ],
    ids=["warming", "ready", "offline"],
)
def test_require_warm_and_ready(state: Readiness, warm_raises: bool, ready_raises: bool) -> None:
    board = HealthBoard(("llm",))
    if state is Readiness.READY:
        board.mark_ready("llm")
    elif state is Readiness.OFFLINE:
        board.mark_offline("llm", "x")
    for check, raises in ((require_warm, warm_raises), (require_ready, ready_raises)):
        if raises:
            with pytest.raises(NotReady) as info:
                check(board, "llm")
            assert (info.value.name, info.value.readiness) == ("llm", state)
        else:
            check(board, "llm")


def test_busy_raised_by_the_step_is_not_retried_forever() -> None:
    lock, board = _setup()
    calls: list[str] = []

    def busy_step() -> None:
        calls.append("llm")
        raise ModelBusy

    steps = [WarmStep("llm", busy_step, ()), WarmStep("speech", _noop, ())]
    with pytest.raises(ModelBusy):
        warm_up(steps, lock, board, 0.01)
    first, second = board.snapshot()
    assert calls == ["llm"]
    assert (first.readiness, first.hint) == (Readiness.OFFLINE, "unexpected ModelBusy")
    assert second.readiness is Readiness.READY

"""Loads each model once at startup, one at a time under the model lock, and
reports progress on the health board."""

import threading
import time
from collections.abc import Callable, Sequence
from contextlib import ExitStack
from dataclasses import dataclass
from typing import Final

from bakikhata.application.errors import ModelBusy
from bakikhata.infrastructure.runtime.health import HealthBoard, Readiness
from bakikhata.infrastructure.runtime.model_lock import ModelLock

COMPONENTS: Final = ("llm", "speech")


@dataclass(frozen=True, slots=True)
class WarmStep:
    name: str
    run: Callable[[], None]
    failures: tuple[type[Exception], ...]  # expected; str(error) becomes the hint


class NotReady(Exception):  # noqa: N818 - name fixed by the API contract
    def __init__(self, name: str, readiness: Readiness) -> None:
        super().__init__(f"{name} is {readiness.value}")
        self.name = name
        self.readiness = readiness


def _run_step(step: WarmStep, lock: ModelLock, board: HealthBoard, retry_s: float) -> None:
    while True:
        with ExitStack() as stack:
            try:
                stack.enter_context(lock.hold())
            except ModelBusy:
                time.sleep(retry_s)  # another caller has the models; wait, never skip
                continue
            step.run()  # a ModelBusy raised here is a wiring bug: it must not loop
        board.mark_ready(step.name)
        return


def warm_up(
    steps: Sequence[WarmStep], lock: ModelLock, board: HealthBoard, retry_s: float = 0.2
) -> None:
    first_unexpected: Exception | None = None
    for step in steps:
        try:
            _run_step(step, lock, board, retry_s)
        except step.failures as error:
            board.mark_offline(step.name, str(error))
        except Exception as error:  # finish the other steps, re-raise below
            board.mark_offline(step.name, f"unexpected {type(error).__name__}")
            first_unexpected = first_unexpected or error
    if first_unexpected is not None:
        raise first_unexpected


def start_warm_up(
    steps: Sequence[WarmStep], lock: ModelLock, board: HealthBoard
) -> threading.Thread:
    thread = threading.Thread(
        target=warm_up, args=(steps, lock, board), name="warm-up", daemon=True
    )
    thread.start()
    return thread


def require_warm(board: HealthBoard, name: str) -> None:
    readiness = board.readiness(name)
    if readiness is Readiness.WARMING:
        raise NotReady(name, readiness)


def require_ready(board: HealthBoard, name: str) -> None:
    readiness = board.readiness(name)
    if readiness is not Readiness.READY:
        raise NotReady(name, readiness)

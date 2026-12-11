"""Time the cold start and a fixed list of warm requests; read peak RSS at the end.
The clock is injected so the numbers are testable; the lock keeps the models apart."""

import fcntl
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from bakikhata.application.ports import Clock
from bakikhata.interface.hardware.proc_stats import peak_rss_mb, read_status


class HardwareBusy(Exception):  # noqa: N818 - plain domain name
    """Another heavy run holds the model lock; timings would be meaningless."""


@dataclass(frozen=True, slots=True)
class HardwareFacts:
    peak_rss_mb: float
    cold_start_s: float
    warm_ms: tuple[float, ...]
    sentences: int


@contextmanager
def exclusive_lock(path: Path) -> Iterator[None]:
    """flock on the shared model lock file; refuses at once, never waits."""
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise HardwareBusy("the model lock is held by another run") from error
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _seconds(clock: Clock, action: Callable[[], object]) -> float:
    began = clock.now()
    action()
    return (clock.now() - began).total_seconds()


def measure(
    requests: Sequence[Callable[[], object]], boot: Callable[[], None], clock: Clock, pid: int
) -> HardwareFacts:
    """boot() runs once and is the cold start; each request is one warm sentence."""
    cold = _seconds(clock, boot)
    warm = tuple(_seconds(clock, request) * 1000.0 for request in requests)
    return HardwareFacts(peak_rss_mb(read_status(pid)), cold, warm, len(warm))

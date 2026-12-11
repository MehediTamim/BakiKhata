"""A scripted stand-in for faster-whisper's WhisperModel: fixed segments, optional failures.
Its transcribe returns a generator, so iteration failures are lazy like the real model's."""

from collections.abc import Iterator, Sequence
from dataclasses import KW_ONLY, dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class Seg:
    text: str
    avg_logprob: float = -0.2
    no_speech_prob: float = 0.1
    tokens: tuple[int, ...] = (1,)


@dataclass(frozen=True, slots=True)
class Info:
    duration_after_vad: float = 1.0


@dataclass
class ScriptedModel:
    segments: Sequence[Seg] = ()
    _: KW_ONLY
    fail_on_call: Exception | None = None
    fail_on_iteration: Exception | None = None
    calls: list[tuple[NDArray[np.float32], dict[str, object]]] = field(
        default_factory=list, init=False
    )

    def transcribe(self, audio: NDArray[np.float32], **options: Any) -> tuple[Iterator[Seg], Info]:
        self.calls.append((audio, dict(options)))
        if self.fail_on_call is not None:
            raise self.fail_on_call
        return self._segments(), Info()

    def _segments(self) -> Iterator[Seg]:
        yield from self.segments
        if self.fail_on_iteration is not None:
            raise self.fail_on_iteration

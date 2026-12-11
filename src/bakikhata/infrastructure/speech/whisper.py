"""Whisper through faster-whisper on the converted CTranslate2 model, with the tuned settings.
Segments become a Transcript or NoSpeech; every model failure becomes SpeechUnavailable."""

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final, Protocol

import numpy as np
from numpy.typing import NDArray

from bakikhata.application.errors import SpeechUnavailable
from bakikhata.application.ports import NoSpeech, Transcript
from bakikhata.infrastructure.speech.audio_prep import AudioPrep, PreparedAudio

DECODE_OPTIONS: Final[Mapping[str, object]] = MappingProxyType(
    {
        "language": "bn",
        "beam_size": 5,
        "temperature": 0.0,
        "without_timestamps": True,
        "condition_on_previous_text": False,
    }
)
# faster-whisper's own VadOptions defaults, named so the run file records what was used.
VAD_PARAMETERS: Final[Mapping[str, object]] = MappingProxyType(
    {
        "threshold": 0.5,
        "min_speech_duration_ms": 0,
        "min_silence_duration_ms": 2000,
        "speech_pad_ms": 400,
    }
)
THREADS: Final = 6
COMPUTE_TYPE: Final = "int8"
_INSTALL_HINT: Final = "faster-whisper is not installed: uv pip install -e '.[speech]'"
_INT16_FULL_SCALE: Final = np.float32(32768.0)


class SegmentLike(Protocol):
    @property
    def text(self) -> str: ...
    @property
    def avg_logprob(self) -> float: ...
    @property
    def no_speech_prob(self) -> float: ...
    @property
    def tokens(self) -> Sequence[int]: ...


class InfoLike(Protocol):
    @property
    def duration_after_vad(self) -> float: ...


class WhisperModelLike(Protocol):
    def transcribe(
        self, audio: NDArray[np.float32], **options: Any
    ) -> tuple[Iterable[SegmentLike], InfoLike]: ...


@dataclass(frozen=True, slots=True)
class Hearing:
    """Everything one decode produced; the eval logs it all, the app keeps text and confidence."""

    text: str
    avg_logprob: float | None
    no_speech_prob: float | None
    speech_s: float


def confidence(avg_logprob: float | None) -> float:
    if avg_logprob is None or not math.isfinite(avg_logprob):
        return 0.0
    # Capped at 0 before exp: a positive logprob is model noise, and a large one would overflow.
    return max(0.0, math.exp(min(avg_logprob, 0.0)))


def outcome(hearing: Hearing) -> Transcript | NoSpeech:
    """The one rule, shared by the app and the eval: blank text is NoSpeech."""
    if not hearing.text.strip():
        return NoSpeech()
    return Transcript(hearing.text, confidence(hearing.avg_logprob))


def load_model(model_dir: Path, threads: int = THREADS) -> WhisperModelLike:
    try:
        found = (model_dir / "model.bin").is_file()
    except OSError as exc:  # EACCES on the folder: our side cannot run, not a missing model
        raise SpeechUnavailable(f"Whisper model folder unreadable: {model_dir}") from exc
    if not found:
        raise SpeechUnavailable(f"Whisper model folder not found: {model_dir}")
    try:
        # Imported here so the app and its text lane start without the speech extra installed.
        from faster_whisper import WhisperModel  # noqa: PLC0415
    except ImportError as exc:
        raise SpeechUnavailable(_INSTALL_HINT) from exc
    try:
        model: WhisperModelLike = WhisperModel(
            str(model_dir), device="cpu", compute_type=COMPUTE_TYPE, cpu_threads=threads
        )
    except Exception as exc:  # ctranslate2 and tokenizers raise unrelated types; all mean no voice
        raise SpeechUnavailable(
            f"Whisper model could not load from {model_dir}: {exc.__class__.__name__}"
        ) from exc
    return model


class WhisperSpeech:
    def __init__(self, model: WhisperModelLike, prep: AudioPrep) -> None:
        self._model = model
        self._prep = prep

    def hear(self, audio: PreparedAudio, *, vad: bool = True) -> Hearing:
        try:
            samples = np.frombuffer(audio.pcm, np.int16).astype(np.float32) / _INT16_FULL_SCALE
            segments, info = self._model.transcribe(
                samples, **DECODE_OPTIONS, vad_filter=vad, vad_parameters=dict(VAD_PARAMETERS)
            )
            # faster-whisper decodes lazily: ctranslate2 errors surface while iterating.
            heard = tuple(segments)
            speech_s = info.duration_after_vad
        except Exception as exc:
            raise SpeechUnavailable(f"Whisper failed: {exc.__class__.__name__}") from exc
        return _hearing(heard, speech_s)

    def transcribe(self, audio: bytes) -> Transcript | NoSpeech:
        return outcome(self.hear(self._prep.prepare(audio, filters=True), vad=True))


def _hearing(segments: Sequence[SegmentLike], speech_s: float) -> Hearing:
    text = " ".join(part for seg in segments if (part := seg.text.strip()))
    return Hearing(
        text=text,
        avg_logprob=_token_weighted_logprob(segments),
        no_speech_prob=max((seg.no_speech_prob for seg in segments), default=None),
        speech_s=speech_s,
    )


def _token_weighted_logprob(segments: Sequence[SegmentLike]) -> float | None:
    # Weighted by tokens so a one-token fragment cannot outvote a full sentence.
    weight = sum(len(seg.tokens) for seg in segments)
    if weight == 0:
        return None
    return sum(seg.avg_logprob * len(seg.tokens) for seg in segments) / weight

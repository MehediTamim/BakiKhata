"""Runs BanSpeech clips through audio prep and Whisper, raw and filtered, into a run file.
Reads only id and file from the manifests, so the system under test never sees a reference."""

import argparse
import json
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from types import MappingProxyType
from typing import Final

from bakikhata.application.errors import AudioRejected
from bakikhata.application.ports import Transcript
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.speech.audio_prep import (
    FILTERS,
    SAMPLE_RATE,
    AudioLimits,
    AudioPrep,
    PreparedAudio,
    find_ffmpeg,
)
from bakikhata.infrastructure.speech.whisper import (
    COMPUTE_TYPE,
    DECODE_OPTIONS,
    THREADS,
    VAD_PARAMETERS,
    WhisperSpeech,
    load_model,
    outcome,
)

# (filters, vad) per pipeline, in the order rows are written.
PIPELINES: Final[Mapping[str, tuple[bool, bool]]] = MappingProxyType(
    {"raw": (False, False), "filtered": (True, True)}
)
# First calls pay one-off setup (model, then VAD); decoding this first keeps it out of timings.
_WARM_UP: Final = PreparedAudio(pcm=b"\x00\x00" * SAMPLE_RATE, seconds=1.0)


@dataclass(frozen=True, slots=True)
class Clip:
    id: str
    path: Path


@dataclass(frozen=True, slots=True)
class RunPlan:
    clips: tuple[Clip, ...]
    model: str


def read_clips(root: Path) -> list[Clip]:
    clips: list[Clip] = []
    for manifest in sorted(root.rglob("manifest.jsonl")):
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                clips.append(Clip(entry["id"], root / entry["file"]))
    return clips


def clip_rows(
    clips: Sequence[Clip], speech: WhisperSpeech, prep: AudioPrep
) -> Iterator[dict[str, object]]:
    for clip in clips:
        for pipeline in PIPELINES:
            yield _row(clip, pipeline, speech, prep)


def _row(clip: Clip, pipeline: str, speech: WhisperSpeech, prep: AudioPrep) -> dict[str, object]:
    filters, vad = PIPELINES[pipeline]
    base: dict[str, object] = {"kind": "clip", "id": clip.id, "pipeline": pipeline}
    audio = clip.path.read_bytes()
    started = time.perf_counter()
    try:
        prepared = prep.prepare(audio, filters=filters)
    except AudioRejected as exc:
        return {**base, **_rejected(exc.reason, time.perf_counter() - started)}
    prep_s = time.perf_counter() - started
    started = time.perf_counter()
    hearing = speech.hear(prepared, vad=vad)
    decode_s = time.perf_counter() - started
    if hearing.text.strip() and hearing.avg_logprob is None:
        # The app would score this 0.0; the run file promises every number on a heard row.
        raise ValueError(f"clip {clip.id} ({pipeline}): text without tokens, no avg_logprob")
    heard = outcome(hearing)
    text, conf = (heard.text, heard.confidence) if isinstance(heard, Transcript) else ("", None)
    return {
        **base,
        "outcome": "no_speech" if conf is None else "heard",
        "reason": None,
        "text": text,
        "avg_logprob": hearing.avg_logprob,
        "no_speech_prob": hearing.no_speech_prob,
        "confidence": conf,
        "audio_s": prepared.seconds,
        "speech_s": hearing.speech_s,
        "decode_s": decode_s,
        "prep_s": prep_s,
    }


def _rejected(reason: str, prep_s: float) -> dict[str, object]:
    return {
        "outcome": "rejected",
        "reason": reason,
        "text": None,
        "avg_logprob": None,
        "no_speech_prob": None,
        "confidence": None,
        "audio_s": None,
        "speech_s": None,
        "decode_s": None,
        "prep_s": prep_s,
    }


def _version(package: str) -> str:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return "not installed"


def run_line(plan: RunPlan, prep: AudioPrep) -> dict[str, object]:
    return {
        "kind": "run",
        "started_at": datetime.now(UTC).isoformat(),
        "model": plan.model,
        "threads": THREADS,
        "compute_type": COMPUTE_TYPE,
        "decode": dict(DECODE_OPTIONS),
        "filters": FILTERS,
        "pipelines": {
            name: {"filters": filters, "vad": vad} for name, (filters, vad) in PIPELINES.items()
        },
        "vad": dict(VAD_PARAMETERS),
        "caps": {"max_audio_s": prep.limits.max_seconds, "max_audio_bytes": prep.limits.max_bytes},
        "versions": {
            "faster_whisper": _version("faster-whisper"),
            "ctranslate2": _version("ctranslate2"),
            "ffmpeg": prep.ffmpeg_version(),
        },
    }


def write_run(out: Path, plan: RunPlan, speech: WhisperSpeech, prep: AudioPrep) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    header = run_line(plan, prep)
    speech.hear(_WARM_UP, vad=False)
    speech.hear(_WARM_UP, vad=True)  # loads the VAD model before the first filtered clip
    written = 0
    with out.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps(header, ensure_ascii=False) + "\n")
        handle.flush()
        for row in clip_rows(plan.clips, speech, prep):
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            written += 1
    return written


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover
    parser = argparse.ArgumentParser(description="Transcribe BanSpeech clips into a run file.")
    parser.add_argument("root", type=Path)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    settings = Settings()
    prep = AudioPrep(find_ffmpeg(), AudioLimits(settings.max_audio_s, settings.max_audio_bytes))
    speech = WhisperSpeech(load_model(args.model), prep)
    plan = RunPlan(tuple(read_clips(args.root)), str(args.model))
    count = write_run(args.out, plan, speech, prep)
    print(f"wrote {count} clip rows to {args.out}")  # noqa: T201
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

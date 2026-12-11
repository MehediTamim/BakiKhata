"""Synthetic audio for the speech tests: sine and silence WAVs, real-ffmpeg transcodes.
No tests live here."""

import io
import math
import struct
import subprocess
import wave
from pathlib import Path

_FFMPEG = "ffmpeg"
_CODECS = {".webm": "libopus", ".m4a": "aac"}


def _wav(frames: bytes, rate: int, channels: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    return buf.getvalue()


def tone_wav(seconds: float, rate: int = 16_000, channels: int = 1, level: float = 0.3) -> bytes:
    n = round(seconds * rate)
    amp = level * 32_767
    samples = [round(amp * math.sin(2 * math.pi * 440 * i / rate)) for i in range(n)]
    frames = b"".join(struct.pack("<h", s) * channels for s in samples)
    return _wav(frames, rate, channels)


def silence_wav(seconds: float) -> bytes:
    return _wav(b"\x00\x00" * round(seconds * 16_000), 16_000, 1)


def transcode(wav: bytes, suffix: str, workdir: Path) -> bytes:
    src, dst = workdir / "in.wav", workdir / f"out{suffix}"
    src.write_bytes(wav)
    cmd = [
        _FFMPEG,
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-i",
        str(src),
        "-c:a",
        _CODECS[suffix],
        str(dst),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=30)  # noqa: S603  # fixed argv, temp paths
    return dst.read_bytes()


def rms(pcm: bytes) -> float:
    count = len(pcm) // 2
    values = struct.unpack(f"<{count}h", pcm[: count * 2])
    return math.sqrt(sum(v * v for v in values) / count) if count else 0.0

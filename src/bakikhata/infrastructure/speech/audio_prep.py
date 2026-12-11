"""Turns any browser or file recording into 16 kHz mono PCM with ffmpeg and enforces the caps.
Bad audio becomes AudioRejected; a missing or stuck ffmpeg becomes SpeechUnavailable."""

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from bakikhata.application.errors import AudioRejected, SpeechUnavailable

SAMPLE_RATE: Final = 16_000
FILTERS: Final = "highpass=f=100,loudnorm"
_BYTES_PER_SECOND: Final = SAMPLE_RATE * 2
_DECODE_SLACK_S: Final = (
    0.25  # lets a slightly-too-long clip decode so it is rejected, not truncated
)
_CAP_TOLERANCE_S: Final = 0.05  # resampling can add a few samples to a clip of exactly the cap
# Browser and phone containers only: playlist demuxers (hls, concat) would read other local files.
_DEMUXERS: Final = "wav,matroska,webm,mov,mp4,m4a,ogg,mp3"


@dataclass(frozen=True, slots=True)
class AudioLimits:
    max_seconds: float
    max_bytes: int
    ffmpeg_timeout_s: float = 10.0


@dataclass(frozen=True, slots=True)
class PreparedAudio:
    pcm: bytes  # signed 16-bit little-endian, 16 kHz, mono
    seconds: float


def find_ffmpeg() -> Path:
    found = shutil.which("ffmpeg")
    if found is None:
        raise SpeechUnavailable("ffmpeg not found on PATH")
    return Path(found)


def _whole_samples(pcm: bytes) -> bytes:
    return pcm[: len(pcm) // 2 * 2]  # drops a trailing half sample


class AudioPrep:
    def __init__(self, ffmpeg: Path, limits: AudioLimits) -> None:
        self._ffmpeg = ffmpeg
        self._limits = limits

    @property
    def limits(self) -> AudioLimits:
        return self._limits

    def ffmpeg_version(self) -> str:
        done = self._run([str(self._ffmpeg), "-nostdin", "-version"], None)
        if done.returncode != 0 or not done.stdout:
            raise SpeechUnavailable("ffmpeg -version failed")
        return done.stdout.decode("utf-8", "replace").splitlines()[0]

    def prepare(self, audio: bytes, *, filters: bool = True) -> PreparedAudio:
        if len(audio) > self._limits.max_bytes:
            raise AudioRejected("too_large")
        if not audio:
            raise AudioRejected("unreadable")
        pcm = self._decode(audio)
        seconds = len(pcm) / _BYTES_PER_SECOND
        if seconds > self._limits.max_seconds + _CAP_TOLERANCE_S:
            raise AudioRejected("too_long")
        if filters:
            pcm = self._filter(pcm)
        return PreparedAudio(pcm=pcm, seconds=len(pcm) / _BYTES_PER_SECOND)

    def _decode(self, audio: bytes) -> bytes:
        try:
            # A temp file, not a pipe: MP4 with the index at the end cannot be decoded from a pipe.
            with tempfile.NamedTemporaryFile(prefix="bk-audio-") as tmp:
                tmp.write(audio)
                tmp.flush()
                done = self._run(self._decode_argv(tmp.name), None)
        except OSError as exc:
            raise SpeechUnavailable(f"temp file failed: {exc.__class__.__name__}") from exc
        if done.returncode < 0:  # killed by a signal: our side failed, not the recording
            raise SpeechUnavailable("ffmpeg was killed")
        if done.returncode != 0 or not done.stdout:
            raise AudioRejected("unreadable")
        return _whole_samples(done.stdout)

    def _decode_argv(self, path: str) -> list[str]:
        cap = f"{self._limits.max_seconds + _DECODE_SLACK_S}"
        return [
            str(self._ffmpeg), "-nostdin", "-v", "error",
            "-protocol_whitelist", "file,crypto",  # playlists must not reach the net
            "-format_whitelist", _DEMUXERS,
            "-i", path, "-t", cap, "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-",
        ]  # fmt: skip

    def _filter(self, pcm: bytes) -> bytes:
        argv = [
            str(self._ffmpeg), "-nostdin", "-v", "error", "-f", "s16le", "-ar", str(SAMPLE_RATE),
            "-ac", "1", "-i", "-", "-af", FILTERS, "-ar", str(SAMPLE_RATE), "-ac", "1",
            "-f", "s16le", "-",
        ]  # fmt: skip
        done = self._run(argv, pcm)
        if done.returncode != 0:
            raise SpeechUnavailable("ffmpeg filter pass failed")
        return _whole_samples(done.stdout)

    def _run(self, argv: list[str], stdin: bytes | None) -> subprocess.CompletedProcess[bytes]:
        try:
            return subprocess.run(  # noqa: S603  # fixed argv; only our temp path and numbers vary
                argv,
                input=stdin,
                capture_output=True,
                timeout=self._limits.ffmpeg_timeout_s,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise SpeechUnavailable(f"ffmpeg could not run: {exc.__class__.__name__}") from exc

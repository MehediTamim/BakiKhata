"""Audio prep fails fast and with the right error when ffmpeg is missing, hanging or broken.
The worker must never hang."""

import errno
import shlex
import tempfile
import time
from pathlib import Path

import pytest

from bakikhata.application.errors import AudioRejected, SpeechUnavailable
from bakikhata.infrastructure.speech.audio_prep import AudioLimits, AudioPrep, find_ffmpeg
from tests.infrastructure.speech.clips import tone_wav

LIMITS = AudioLimits(10.0, 2_000_000)


def _script(path: Path, body: str) -> Path:
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return path


def _logging_ffmpeg(log: Path, real: Path) -> str:
    return f'echo "$*" >> {shlex.quote(str(log))}\nexec {shlex.quote(str(real))} "$@"'


def test_over_the_size_cap_is_rejected_before_ffmpeg_runs() -> None:
    prep = AudioPrep(Path("/nonexistent/ffmpeg"), AudioLimits(10.0, 1_000))
    with pytest.raises(AudioRejected) as err:
        prep.prepare(b"x" * 1_001)
    assert err.value.reason == "too_large"


def test_missing_ffmpeg_is_speech_unavailable(tmp_path: Path) -> None:
    with pytest.raises(SpeechUnavailable):
        AudioPrep(tmp_path / "no-ffmpeg", LIMITS).prepare(tone_wav(1.0))


def test_hanging_ffmpeg_is_speech_unavailable_within_the_timeout(tmp_path: Path) -> None:
    fake = _script(tmp_path / "ffmpeg", "sleep 5")
    prep = AudioPrep(fake, AudioLimits(10.0, 2_000_000, ffmpeg_timeout_s=0.3))
    start = time.monotonic()
    with pytest.raises(SpeechUnavailable):
        prep.prepare(tone_wav(1.0))
    assert time.monotonic() - start < 2.0


def test_filter_failure_is_speech_unavailable_not_rejected(tmp_path: Path) -> None:
    real = find_ffmpeg()
    fake = _script(
        tmp_path / "ffmpeg",
        f'case "$*" in *-af*) exit 1;; esac\nexec {shlex.quote(str(real))} "$@"',
    )
    prep = AudioPrep(fake, LIMITS)
    with pytest.raises(SpeechUnavailable):
        prep.prepare(tone_wav(1.0), filters=True)
    assert prep.prepare(tone_wav(1.0), filters=False).seconds == pytest.approx(1.0, abs=0.02)


def test_find_ffmpeg_without_it_on_path_is_speech_unavailable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(SpeechUnavailable):
        find_ffmpeg()


def test_temp_file_failure_is_speech_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def full_disk(*_args: object, **_kwargs: object) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", full_disk)
    with pytest.raises(SpeechUnavailable) as err:
        AudioPrep(find_ffmpeg(), LIMITS).prepare(tone_wav(1.0))
    assert isinstance(err.value.__cause__, OSError)


def test_long_file_decode_is_bounded(tmp_path: Path) -> None:
    log = tmp_path / "argv.log"
    real = find_ffmpeg()
    fake = _script(tmp_path / "ffmpeg", _logging_ffmpeg(log, real))
    with pytest.raises(AudioRejected):
        AudioPrep(fake, LIMITS).prepare(tone_wav(30.0))
    first = log.read_text().splitlines()[0]
    assert "-t 10.25" in first


def test_ffmpeg_killed_by_a_signal_is_speech_unavailable(tmp_path: Path) -> None:
    fake = _script(tmp_path / "ffmpeg", "kill -9 $$")
    with pytest.raises(SpeechUnavailable):
        AudioPrep(fake, LIMITS).prepare(tone_wav(1.0))


def test_decode_blocks_network_protocols(tmp_path: Path) -> None:
    log = tmp_path / "argv.log"
    real = find_ffmpeg()
    fake = _script(tmp_path / "ffmpeg", _logging_ffmpeg(log, real))
    AudioPrep(fake, LIMITS).prepare(tone_wav(1.0), filters=False)
    whitelists = (
        "-protocol_whitelist file,crypto -format_whitelist wav,matroska,webm,mov,mp4,m4a,ogg,mp3"
    )
    assert f"{whitelists} -i" in log.read_text()


@pytest.mark.parametrize(
    "playlist",
    ["#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1.0,\n{wav}\n#EXT-X-ENDLIST\n",
     "ffconcat version 1.0\nfile local.wav\n"],
    ids=["m3u8", "ffconcat"],
)  # fmt: skip
def test_playlist_upload_cannot_read_local_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, playlist: str
) -> None:
    wav = tmp_path / "local.wav"
    wav.write_bytes(tone_wav(1.0))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))  # the upload lands beside local.wav
    with pytest.raises(AudioRejected) as err:
        AudioPrep(find_ffmpeg(), LIMITS).prepare(playlist.format(wav=wav).encode())
    assert err.value.reason == "unreadable"


def test_ffmpeg_version_is_the_first_line_and_a_failure_is_unavailable(tmp_path: Path) -> None:
    assert AudioPrep(find_ffmpeg(), LIMITS).ffmpeg_version().startswith("ffmpeg version ")
    with pytest.raises(SpeechUnavailable):
        AudioPrep(_script(tmp_path / "ffmpeg", "exit 1"), LIMITS).ffmpeg_version()

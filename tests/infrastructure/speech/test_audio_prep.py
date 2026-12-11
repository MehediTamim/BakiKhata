"""Audio prep decodes browser and phone recordings to 16 kHz mono PCM and enforces the cap.
Uses the real ffmpeg on synthetic clips."""

from pathlib import Path

import pytest

from bakikhata.application.errors import AudioRejected
from bakikhata.infrastructure.speech.audio_prep import AudioLimits, AudioPrep, find_ffmpeg
from tests.infrastructure.speech.clips import rms, tone_wav, transcode


@pytest.fixture
def prep() -> AudioPrep:
    return AudioPrep(find_ffmpeg(), AudioLimits(10.0, 2_000_000))


def test_sixteen_khz_mono_wav_keeps_its_length(prep: AudioPrep) -> None:
    out = prep.prepare(tone_wav(2.0))
    assert out.seconds == pytest.approx(2.0, abs=0.02)
    assert len(out.pcm) % 2 == 0


@pytest.mark.parametrize("kind", ["wav-48k-stereo", "webm-opus", "m4a-aac"])
def test_browser_formats_decode_to_sixteen_khz_mono(
    prep: AudioPrep, tmp_path: Path, kind: str
) -> None:
    if kind == "wav-48k-stereo":
        audio = tone_wav(1.5, 48_000, 2)
    else:
        audio = transcode(tone_wav(1.5), ".webm" if kind == "webm-opus" else ".m4a", tmp_path)
    assert prep.prepare(audio).seconds == pytest.approx(1.5, abs=0.08)


@pytest.mark.parametrize(
    ("rate", "channels"), [(16_000, 1), (48_000, 2)], ids=["16k-mono", "48k-stereo"]
)
def test_exactly_ten_seconds_is_accepted(prep: AudioPrep, rate: int, channels: int) -> None:
    assert prep.prepare(tone_wav(10.0, rate, channels)).seconds == pytest.approx(10.0, abs=0.05)


@pytest.mark.parametrize("seconds", [10.2, 30.0])
def test_over_the_cap_is_too_long(prep: AudioPrep, seconds: float) -> None:
    with pytest.raises(AudioRejected) as err:
        prep.prepare(tone_wav(seconds))
    assert err.value.reason == "too_long"


@pytest.mark.parametrize(
    "audio",
    [b"", b"not audio" * 100, tone_wav(1.0)[:44]],
    ids=["empty", "garbage", "header-only"],
)
def test_unreadable_input_is_rejected(prep: AudioPrep, audio: bytes) -> None:
    with pytest.raises(AudioRejected) as err:
        prep.prepare(audio)
    assert err.value.reason == "unreadable"


def test_filters_raise_a_quiet_recording(prep: AudioPrep) -> None:
    quiet = tone_wav(2.0, level=0.003)
    raw = prep.prepare(quiet, filters=False)
    filtered = prep.prepare(quiet)
    assert rms(filtered.pcm) > 3 * rms(raw.pcm)
    assert filtered.seconds == pytest.approx(raw.seconds, abs=0.05)


def test_limits_are_visible_for_the_run_record(prep: AudioPrep) -> None:
    assert prep.limits == AudioLimits(10.0, 2_000_000)

"""Smoke tests on the real Whisper model: silence stays silent, a real voice gives Bangla.
Opt-in (`make speech-live`, under the model lock); skipped when the model folder is absent."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from bakikhata.application.ports import NoSpeech, Transcript
from bakikhata.infrastructure.speech.audio_prep import AudioLimits, AudioPrep, find_ffmpeg
from bakikhata.infrastructure.speech.whisper import WhisperSpeech, load_model
from tests.infrastructure.speech.clips import silence_wav

pytestmark = pytest.mark.live

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = ROOT / "models/whisper-bangla-ct2"
REAL_VOICE = ROOT / "eval/raw/speech_public/banspeech/audio/audio_books_001.wav"


@pytest.fixture(scope="module")
def whisper() -> Iterator[WhisperSpeech]:
    if not (MODEL_DIR / "model.bin").exists():
        pytest.skip(f"Whisper model not found in {MODEL_DIR}")
    prep = AudioPrep(find_ffmpeg(), AudioLimits(10.0, 2_000_000))
    yield WhisperSpeech(load_model(MODEL_DIR), prep)


def test_live_silence_is_no_speech(whisper: WhisperSpeech) -> None:
    assert whisper.transcribe(silence_wav(2.0)) == NoSpeech()


def test_live_real_voice_gives_bangla_text_and_a_confidence(whisper: WhisperSpeech) -> None:
    if not REAL_VOICE.exists():
        pytest.skip(f"public clip not downloaded: {REAL_VOICE.name}")
    result = whisper.transcribe(REAL_VOICE.read_bytes())
    assert isinstance(result, Transcript)
    assert any("ঀ" <= ch <= "৿" for ch in result.text)
    assert 0.0 < result.confidence <= 1.0

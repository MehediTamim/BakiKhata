"""The application errors carry what the interface needs to answer the shopkeeper.
KhataCorrupted names the 1-based file line so the app can refuse to start with a pointer."""

import math

import pytest

from bakikhata.application.errors import (
    AudioRejected,
    KhataConflict,
    KhataCorrupted,
    KhataReadFailed,
    KhataWriteFailed,
    ModelBusy,
    SpeechUnavailable,
)
from bakikhata.application.ports import LoadedKhata, Transcript
from bakikhata.domain.khata.khata import Khata


def test_corrupted_names_line_and_reason() -> None:
    error = KhataCorrupted(7, "chain")
    assert error.line_number == 7
    assert error.reason == "chain"
    assert "7" in str(error)


def test_store_and_busy_errors_are_exceptions() -> None:
    assert issubclass(KhataConflict, Exception)
    assert issubclass(KhataReadFailed, Exception)
    assert issubclass(KhataWriteFailed, Exception)
    assert issubclass(ModelBusy, Exception)


def test_loaded_khata_reports_a_clean_tail() -> None:
    loaded = LoadedKhata(Khata(), 0)
    assert loaded.khata.lines == ()
    assert loaded.torn_tail_bytes == 0


def test_transcript_keeps_text_and_confidence() -> None:
    heard = Transcript("করিম পাঁচশ টাকা বাকি নিল", 0.9)
    assert heard.text == "করিম পাঁচশ টাকা বাকি নিল"
    assert heard.confidence == 0.9
    assert Transcript("হ্যাঁ", 0.0).confidence == 0.0
    assert Transcript("হ্যাঁ", 1.0).confidence == 1.0


@pytest.mark.parametrize("text", ["", "   "])
def test_transcript_rejects_blank_text(text: str) -> None:
    with pytest.raises(ValueError):
        Transcript(text, 0.5)


@pytest.mark.parametrize("confidence", [-0.01, 1.01, math.nan, math.inf])
def test_transcript_rejects_bad_confidence(confidence: float) -> None:
    with pytest.raises(ValueError):
        Transcript("হ্যাঁ", confidence)


def test_audio_rejected_names_its_reason() -> None:
    error = AudioRejected("too_long")
    assert error.reason == "too_long"
    assert "too_long" in str(error)


def test_speech_unavailable_is_an_exception() -> None:
    assert issubclass(SpeechUnavailable, Exception)

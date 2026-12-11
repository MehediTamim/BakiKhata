"""take_voice sends heard speech to take_message once and asks to repeat on silence.
Rejected audio and an unavailable model pass through untouched."""

import pytest

from bakikhata.application.errors import AudioRejected, SpeechUnavailable
from bakikhata.application.ports import NoSpeech, SpeechToText, Transcript
from bakikhata.application.take_voice import Heard, NotHeard, take_voice
from tests.fakes.speech_to_text import FakeSpeech


class Recorder:
    def __init__(self) -> None:
        self.got: list[Transcript] = []

    def __call__(self, transcript: Transcript) -> str:
        self.got.append(transcript)
        return "reply"


def test_heard_voice_goes_to_take_message_once() -> None:
    transcript = Transcript("করিম পাঁচশ টাকা বাকি নিল", 0.91)
    recorder = Recorder()

    result = take_voice(b"\x00", FakeSpeech(transcript), recorder)

    assert result == Heard(transcript, "reply")
    assert recorder.got == [transcript]


def test_low_confidence_still_reaches_take_message_with_its_confidence() -> None:
    recorder = Recorder()

    take_voice(b"\x00", FakeSpeech(Transcript("করিম", 0.2)), recorder)

    assert recorder.got[0].confidence == 0.2


def test_silence_asks_to_repeat_and_never_calls_take_message() -> None:
    recorder = Recorder()

    result = take_voice(b"\x00", FakeSpeech(NoSpeech()), recorder)

    assert result == NotHeard("আবার বলুন")
    assert recorder.got == []


@pytest.mark.parametrize("error", [AudioRejected("too_long"), SpeechUnavailable("down")])
def test_rejected_audio_propagates_and_nothing_follows(error: Exception) -> None:
    recorder = Recorder()

    with pytest.raises(type(error)) as raised:
        take_voice(b"\x00", FakeSpeech(error), recorder)

    assert raised.value is error
    assert recorder.got == []


def test_audio_bytes_reach_speech_unchanged() -> None:
    speech = FakeSpeech(NoSpeech())

    take_voice(b"\x00\x01", speech, Recorder())

    assert speech.heard == [b"\x00\x01"]


def test_empty_script_raises_lookup_error() -> None:
    with pytest.raises(LookupError, match="no scripted reply left"):
        FakeSpeech().transcribe(b"")


def test_fake_speech_fits_the_port() -> None:
    speech: SpeechToText = FakeSpeech(NoSpeech())  # mypy proves the fake matches the port
    assert speech.transcribe(b"") == NoSpeech()

"""The Whisper adapter decodes with the measured settings and turns segments into a transcript.
Silence is NoSpeech; every model failure, even one raised mid-iteration, is SpeechUnavailable."""

import math
import struct

import numpy as np
import pytest

from bakikhata.application.errors import AudioRejected, SpeechUnavailable
from bakikhata.application.ports import NoSpeech, SpeechToText, Transcript
from bakikhata.infrastructure.speech.audio_prep import (
    AudioLimits,
    AudioPrep,
    PreparedAudio,
    find_ffmpeg,
)
from bakikhata.infrastructure.speech.whisper import Hearing, WhisperSpeech, confidence, outcome
from tests.infrastructure.speech.clips import tone_wav
from tests.infrastructure.speech.scripted_model import ScriptedModel, Seg

ONE_SECOND = PreparedAudio(pcm=b"\x00\x00" * 16_000, seconds=1.0)
OOM = "ctranslate2 out of memory"


@pytest.fixture
def prep() -> AudioPrep:
    return AudioPrep(find_ffmpeg(), AudioLimits(10.0, 2_000_000))


def speech(model: ScriptedModel, prep: AudioPrep) -> WhisperSpeech:
    return WhisperSpeech(model, prep)


def test_decodes_with_the_measured_settings(prep: AudioPrep) -> None:
    model = ScriptedModel()
    speech(model, prep).hear(ONE_SECOND, vad=True)
    assert model.calls[0][1] == {
        "language": "bn",
        "beam_size": 5,
        "temperature": 0.0,
        "without_timestamps": True,
        "condition_on_previous_text": False,
        "vad_filter": True,
        "vad_parameters": {
            "threshold": 0.5,
            "min_speech_duration_ms": 0,
            "min_silence_duration_ms": 2000,
            "speech_pad_ms": 400,
        },
    }


def test_raw_pipeline_turns_vad_off(prep: AudioPrep) -> None:
    model = ScriptedModel()
    speech(model, prep).hear(ONE_SECOND, vad=False)
    assert model.calls[0][1]["vad_filter"] is False


def test_pcm_reaches_the_model_as_float32_between_minus_one_and_one(prep: AudioPrep) -> None:
    model = ScriptedModel()
    pcm = struct.pack("<3h", -32768, 0, 16384)
    speech(model, prep).hear(PreparedAudio(pcm=pcm, seconds=3 / 16_000))
    samples = model.calls[0][0]
    assert samples.dtype == np.float32
    assert samples.tolist() == [-1.0, 0.0, 0.5]


def test_segments_join_into_one_stripped_text(prep: AudioPrep) -> None:
    model = ScriptedModel([Seg(" করিম পাঁচশ"), Seg(" টাকা বাকি নিল ")])
    hearing = speech(model, prep).hear(ONE_SECOND)
    assert hearing.text == "করিম পাঁচশ টাকা বাকি নিল"
    assert hearing.speech_s == 1.0


def test_logprob_is_token_weighted_and_no_speech_is_the_highest(prep: AudioPrep) -> None:
    model = ScriptedModel([Seg("ক", -0.1, 0.1, (1, 2, 3)), Seg("খ", -0.5, 0.4, (4,))])
    hearing = speech(model, prep).hear(ONE_SECOND)
    assert hearing.avg_logprob == pytest.approx(-0.2)
    assert hearing.no_speech_prob == 0.4


def test_no_segments_hear_nothing_measurable(prep: AudioPrep) -> None:
    hearing = speech(ScriptedModel(), prep).hear(ONE_SECOND)
    assert (hearing.text, hearing.avg_logprob, hearing.no_speech_prob) == ("", None, None)


@pytest.mark.parametrize(
    ("avg_logprob", "expected"),
    [
        (-0.2, math.exp(-0.2)),
        (0.0, 1.0),
        (0.3, 1.0),
        (1000.0, 1.0),
        (None, 0.0),
        (math.nan, 0.0),
        (-math.inf, 0.0),
    ],
    ids=["exp", "zero", "positive-clamped", "no-overflow", "none", "nan", "minus-inf"],
)
def test_confidence_is_exp_of_logprob_clamped(avg_logprob: float | None, expected: float) -> None:
    assert confidence(avg_logprob) == pytest.approx(expected)


def test_transcribe_returns_a_transcript_with_its_confidence(prep: AudioPrep) -> None:
    model = ScriptedModel([Seg("করিম পাঁচশ টাকা বাকি নিল", -0.2)])
    port: SpeechToText = speech(model, prep)  # mypy proves the adapter fits the port
    result = port.transcribe(tone_wav(1.0))
    assert isinstance(result, Transcript)
    assert result.text == "করিম পাঁচশ টাকা বাকি নিল"
    assert result.confidence == pytest.approx(math.exp(-0.2))


def test_no_segments_is_no_speech(prep: AudioPrep) -> None:
    assert speech(ScriptedModel(), prep).transcribe(tone_wav(1.0)) == NoSpeech()


def test_whitespace_only_is_no_speech(prep: AudioPrep) -> None:
    model = ScriptedModel([Seg("  ")])
    assert speech(model, prep).transcribe(tone_wav(1.0)) == NoSpeech()


def test_error_at_the_call_is_speech_unavailable(prep: AudioPrep) -> None:
    failure = RuntimeError(OOM)
    model = ScriptedModel(fail_on_call=failure)
    with pytest.raises(SpeechUnavailable) as caught:
        speech(model, prep).transcribe(tone_wav(1.0))
    assert caught.value.__cause__ is failure


def test_error_while_iterating_segments_is_speech_unavailable(prep: AudioPrep) -> None:
    failure = RuntimeError(OOM)
    model = ScriptedModel([Seg("করিম")], fail_on_iteration=failure)
    with pytest.raises(SpeechUnavailable) as caught:
        speech(model, prep).transcribe(tone_wav(1.0))
    assert caught.value.__cause__ is failure


def test_rejected_audio_never_reaches_the_model(prep: AudioPrep) -> None:
    model = ScriptedModel([Seg("করিম")])
    with pytest.raises(AudioRejected) as caught:
        speech(model, prep).transcribe(tone_wav(10.5))
    assert caught.value.reason == "too_long"
    assert model.calls == []


def test_odd_length_pcm_is_speech_unavailable(prep: AudioPrep) -> None:
    with pytest.raises(SpeechUnavailable) as caught:
        speech(ScriptedModel(), prep).hear(PreparedAudio(pcm=b"\x00", seconds=0.0))
    assert isinstance(caught.value.__cause__, ValueError)


@pytest.mark.parametrize(
    ("hearing", "expected"),
    [
        (Hearing("করিম", -0.2, 0.1, 1.0), Transcript("করিম", math.exp(-0.2))),
        (Hearing("করিম", None, None, 1.0), Transcript("করিম", 0.0)),
        (Hearing("", None, None, 0.0), NoSpeech()),
        (Hearing("  ", -0.2, 0.1, 1.0), NoSpeech()),
    ],
    ids=["heard", "tokenless", "empty", "blank"],
)
def test_outcome_is_the_one_rule_for_heard_or_not(
    hearing: Hearing, expected: Transcript | NoSpeech
) -> None:
    assert outcome(hearing) == expected

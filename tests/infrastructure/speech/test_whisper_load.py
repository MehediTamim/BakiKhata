"""Loading the Whisper model: a missing, unreadable or broken folder is SpeechUnavailable.
The VAD parameters we name are faster-whisper's own defaults, as measured."""

import os
from pathlib import Path

import pytest

from bakikhata.application.errors import SpeechUnavailable
from bakikhata.infrastructure.speech.whisper import VAD_PARAMETERS, load_model


def test_missing_model_folder_is_speech_unavailable_naming_it(tmp_path: Path) -> None:
    with pytest.raises(SpeechUnavailable, match="nope"):
        load_model(tmp_path / "nope")


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any folder")
def test_unreadable_model_dir_is_speech_unavailable(tmp_path: Path) -> None:
    locked = tmp_path / "model"
    locked.mkdir()
    locked.chmod(0o000)
    try:
        with pytest.raises(SpeechUnavailable) as caught:
            load_model(locked)
    finally:
        locked.chmod(0o700)
    assert isinstance(caught.value.__cause__, PermissionError)


def test_broken_model_file_is_speech_unavailable(tmp_path: Path) -> None:
    (tmp_path / "model.bin").write_bytes(b"garbage")
    (tmp_path / "config.json").write_text("{}")
    with pytest.raises(SpeechUnavailable) as caught:
        load_model(tmp_path)
    assert caught.value.__cause__ is not None
    assert not isinstance(caught.value.__cause__, ImportError)


def test_vad_parameters_are_faster_whisper_defaults() -> None:
    vad = pytest.importorskip("faster_whisper.vad")
    assert vad.VadOptions(**VAD_PARAMETERS) == vad.VadOptions()

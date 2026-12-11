"""POST /api/voice/partial: a transcript of the audio so far; never a turn, never a write."""

from fastapi.testclient import TestClient

from bakikhata.application.errors import AudioRejected, SpeechUnavailable
from bakikhata.application.ports import NoSpeech, Transcript
from bakikhata.domain.conversation import replies_edge
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.runtime.health import HealthBoard, Readiness
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.routes.voice_partial import partial_routes
from bakikhata.interface.api.speech_slot import SpeechSlot
from tests.application.shop_fixtures import make_shop
from tests.fakes.speech_to_text import FakeSpeech
from tests.fakes.turn_sink import RecordingSink
from tests.interface.api.clients import client_for

AUDIO = b"RIFF-fake-audio"
HEARD = "করিম পাঁচশ"


def _client(
    speech: FakeSpeech,
    *,
    lock: ModelLock | None = None,
    board: HealthBoard | None = None,
    sink: RecordingSink | None = None,
) -> tuple[TestClient, ModelLock]:
    if board is None:
        board = HealthBoard(("llm", "speech"))
        board.mark_ready("speech")
    slot = SpeechSlot()
    if board.readiness("speech") is Readiness.READY:
        slot.put(speech)
    model_lock = lock or ModelLock()
    router = partial_routes(make_shop().settings, model_lock, board, slot)
    return client_for(router, sink or RecordingSink()), model_lock


def test_returns_the_partial_transcript() -> None:
    speech = FakeSpeech(Transcript(HEARD, 0.8))
    client, _ = _client(speech)
    response = client.post("/api/voice/partial", content=AUDIO)
    assert response.status_code == 200
    assert response.json() == {"text": HEARD, "busy": False}
    assert speech.heard == [AUDIO]


def test_silence_is_empty_text_not_busy() -> None:
    client, _ = _client(FakeSpeech(NoSpeech()))
    assert client.post("/api/voice/partial", content=AUDIO).json() == {"text": "", "busy": False}


def test_a_taken_model_lock_is_busy_and_the_engine_is_not_run() -> None:
    speech = FakeSpeech(Transcript(HEARD, 0.8))
    client, lock = _client(speech)
    with lock.hold():
        response = client.post("/api/voice/partial", content=AUDIO)
    assert response.status_code == 200
    assert response.json() == {"text": "", "busy": True}
    assert speech.heard == []


def test_the_lock_is_released_so_partials_run_one_after_another() -> None:
    client, lock = _client(FakeSpeech(Transcript("এক", 0.8), Transcript("দুই", 0.8)))
    assert client.post("/api/voice/partial", content=AUDIO).json()["text"] == "এক"
    assert client.post("/api/voice/partial", content=AUDIO).json()["text"] == "দুই"
    with lock.hold():
        pass


def test_a_second_partial_while_one_runs_is_busy() -> None:
    inner: list[dict[str, object]] = []

    class Reentrant(FakeSpeech):
        def transcribe(self, audio: bytes) -> Transcript | NoSpeech:
            inner.append(client.post("/api/voice/partial", content=AUDIO).json())
            return Transcript(HEARD, 0.8)

    client, _ = _client(Reentrant())
    assert client.post("/api/voice/partial", content=AUDIO).json()["text"] == HEARD
    assert inner == [{"text": "", "busy": True}]


def test_the_lock_is_released_when_the_engine_fails() -> None:
    client, lock = _client(FakeSpeech(AudioRejected("too_long")))
    assert client.post("/api/voice/partial", content=AUDIO).status_code == 422
    with lock.hold():
        pass


def test_oversize_body_is_rejected_before_the_engine_runs() -> None:
    speech = FakeSpeech()
    client, _ = _client(speech)
    too_big = b"x" * (Settings().max_audio_bytes + 1)
    response = client.post("/api/voice/partial", content=too_big)
    assert response.status_code == 422
    assert response.json()["detail"] == "too_large"
    assert speech.heard == []


def test_audio_over_the_length_cap_is_rejected_like_voice() -> None:
    client, _ = _client(FakeSpeech(AudioRejected("too_long")))
    response = client.post("/api/voice/partial", content=AUDIO)
    assert (response.status_code, response.json()["detail"]) == (422, "too_long")


def test_speech_offline_is_the_voice_off_shape() -> None:
    board = HealthBoard(("llm", "speech"))
    board.mark_offline("speech", "voice off")
    speech = FakeSpeech()
    client, _ = _client(speech, board=board)
    response = client.post("/api/voice/partial", content=AUDIO)
    assert response.status_code == 503
    assert response.json()["error"] == "voice_off"
    assert response.json()["text"] == replies_edge.VOICE_OFF
    assert speech.heard == []


def test_a_failing_engine_turns_voice_off_like_voice() -> None:
    client, _ = _client(FakeSpeech(SpeechUnavailable("gone")))
    response = client.post("/api/voice/partial", content=AUDIO)
    assert (response.status_code, response.json()["error"]) == (503, "voice_off")


def test_no_trace_record_is_written_on_any_outcome() -> None:
    sink = RecordingSink()
    client, lock = _client(FakeSpeech(Transcript(HEARD, 0.8), AudioRejected("too_long")), sink=sink)
    client.post("/api/voice/partial", content=AUDIO)
    client.post("/api/voice/partial", content=AUDIO)
    with lock.hold():
        client.post("/api/voice/partial", content=AUDIO)
    assert sink.records == []

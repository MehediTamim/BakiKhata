"""POST /api/voice through the real use cases, with a fake speech engine."""

from fastapi.testclient import TestClient

from bakikhata.application.errors import AudioRejected, SpeechUnavailable
from bakikhata.application.ports import NoSpeech, Transcript
from bakikhata.application.session import Shop
from bakikhata.domain.conversation import replies, replies_edge
from bakikhata.domain.conversation.intent import Intent
from bakikhata.infrastructure.runtime.health import HealthBoard, Readiness
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.routes.messages import message_routes
from bakikhata.interface.api.routes.voice import voice_routes
from bakikhata.interface.api.speech_slot import SpeechSlot
from tests.application.shop_fixtures import make_shop
from tests.fakes.intent_model import FakeIntentModel, said
from tests.fakes.speech_to_text import FakeSpeech
from tests.fakes.tracer import RecordingTracer
from tests.interface.api.clients import client_for

HEARD = "করিম পাঁচশ টাকা বাকি নিল"
AUDIO = b"RIFF-fake-audio"


def _app(
    shop: Shop,
    speech: FakeSpeech,
    *,
    lock: ModelLock | None = None,
    board: HealthBoard | None = None,
) -> tuple[TestClient, HealthBoard]:
    if board is None:
        board = HealthBoard(("llm", "speech"))
        board.mark_ready("llm")
        board.mark_ready("speech")
    slot = SpeechSlot()
    if board.readiness("speech") is Readiness.READY:
        slot.put(speech)
    conversation = Conversation(lock or ModelLock(), "b", RecordingTracer())
    router = voice_routes(shop, conversation, board, slot)
    router.include_router(message_routes(shop, conversation, board))
    return client_for(router, lambda _record: None), board


def test_voice_credit_reads_back_with_what_was_heard() -> None:
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"))
    client, _ = _app(make_shop(model), FakeSpeech(Transcript(HEARD, 0.9)))
    body = client.post("/api/voice", content=AUDIO).json()
    assert body["heard"] == HEARD
    assert body["choices"] == ["হ্যাঁ", "না"]


def test_silence_asks_to_repeat_and_calls_no_model() -> None:
    model = FakeIntentModel()
    client, _ = _app(make_shop(model), FakeSpeech(NoSpeech()))
    response = client.post("/api/voice", content=AUDIO)
    assert response.status_code == 200
    assert response.json()["text"] == "আবার বলুন"
    assert response.json()["behaviour"] == "ask"
    assert model.calls == []


def test_rejected_audio_is_422_rerecord() -> None:
    client, _ = _app(make_shop(), FakeSpeech(AudioRejected("too_long")))
    response = client.post("/api/voice", content=AUDIO)
    assert response.status_code == 422
    assert response.json()["error"] == "audio_rejected"
    assert response.json()["detail"] == "too_long"


def test_speech_failure_turns_the_voice_lane_off() -> None:
    client, board = _app(make_shop(), FakeSpeech(SpeechUnavailable("no model at /x")))
    response = client.post("/api/voice", content=AUDIO)
    assert response.status_code == 503
    assert response.json()["error"] == "voice_off"
    assert response.json()["text"] == replies_edge.VOICE_OFF
    assert board.readiness("speech") is Readiness.OFFLINE
    hint = next(c.hint for c in board.snapshot() if c.name == "speech")
    assert hint == "no model at /x"


def test_speech_warming_is_503_wait() -> None:
    board = HealthBoard(("llm", "speech"))
    board.mark_ready("llm")
    speech = FakeSpeech()
    client, _ = _app(make_shop(), speech, board=board)
    response = client.post("/api/voice", content=AUDIO)
    assert response.status_code == 503
    assert response.json()["error"] == "warming"
    assert speech.heard == []


def test_speech_offline_is_503_voice_off() -> None:
    board = HealthBoard(("llm", "speech"))
    board.mark_ready("llm")
    board.mark_offline("speech", "voice off")
    speech = FakeSpeech()
    client, _ = _app(make_shop(), speech, board=board)
    response = client.post("/api/voice", content=AUDIO)
    assert response.status_code == 503
    assert response.json()["error"] == "voice_off"
    assert speech.heard == []


def test_voice_while_busy_is_503() -> None:
    lock = ModelLock()
    speech = FakeSpeech()
    client, _ = _app(make_shop(), speech, lock=lock)
    with lock.hold():
        response = client.post("/api/voice", content=AUDIO)
    assert response.status_code == 503
    assert response.json() == {"error": "busy", "text": replies.PLEASE_WAIT, "detail": None}
    assert speech.heard == []


def test_voice_read_back_then_tap_yes_writes() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    client, _ = _app(shop, FakeSpeech(Transcript(HEARD, 0.9)))
    token = client.post("/api/voice", content=AUDIO).json()["turn"]
    tapped = client.post("/api/messages", json={"text": "হ্যাঁ", "turn": token})
    assert tapped.status_code == 200
    assert len(shop.store.load().khata.lines) == 1

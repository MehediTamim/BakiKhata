"""POST /api/messages carries where the text came from: typed, or spoken and transcribed."""

from fastapi.testclient import TestClient

from bakikhata.application.session import Shop
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.khata.entry import Entry
from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.routes.messages import message_routes
from tests.application.shop_fixtures import make_shop
from tests.fakes.intent_model import FakeIntentModel, said
from tests.fakes.tracer import RecordingTracer
from tests.interface.api.clients import client_for

SENTENCE = "করিমের ৫০০ টাকা বাকি"
YES = "হ্যাঁ"


def _client(shop: Shop) -> TestClient:
    board = HealthBoard(("llm", "speech"))
    board.mark_ready("llm")
    conversation = Conversation(ModelLock(), "b", RecordingTracer())
    return client_for(message_routes(shop, conversation, board), lambda _: None)


def _saved_source(payload: dict[str, str]) -> str:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    client = _client(shop)
    first = client.post("/api/messages", json=payload).json()
    client.post("/api/messages", json={"text": YES, "turn": first["turn"]})
    (line,) = shop.store.load().khata.lines
    assert isinstance(line, Entry)
    return line.source


def test_a_transcript_sent_from_the_mic_is_saved_as_voice() -> None:
    assert _saved_source({"text": SENTENCE, "source": "voice"}) == "voice"


def test_a_typed_message_is_saved_as_text() -> None:
    assert _saved_source({"text": SENTENCE}) == "text"


def test_an_unknown_source_is_refused() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    response = _client(shop).post("/api/messages", json={"text": SENTENCE, "source": "radio"})
    assert response.status_code == 422
    assert shop.store.load().khata.lines == ()

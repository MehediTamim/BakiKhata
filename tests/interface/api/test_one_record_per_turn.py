"""An error inside a turn leaves one trace record, not two (Conversation's and the handler's)."""

from fastapi.testclient import TestClient

from bakikhata.domain.conversation.intent import Intent
from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.errors import error_reply
from bakikhata.interface.api.routes.messages import message_routes
from bakikhata.interface.api.turn_trace import trace_sink
from tests.application.shop_fixtures import make_shop
from tests.fakes.intent_model import FakeIntentModel, said
from tests.fakes.tracer import RecordingTracer
from tests.interface.api.clients import client_for
from tests.interface.api.test_conversation import _FailsOnce

SENTENCE = "করিমের ৫০০ টাকা বাকি"


def _client() -> tuple[TestClient, RecordingTracer]:
    tracer = RecordingTracer()
    board = HealthBoard(("llm", "speech"))
    board.mark_ready("llm")
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")), store=_FailsOnce())
    conversation = Conversation(ModelLock(), "b", tracer, lambda e: error_reply(e)[1].error)
    router = message_routes(shop, conversation, board)
    return client_for(router, trace_sink(tracer)), tracer


def test_write_failure_inside_a_turn_is_one_record_with_its_kind() -> None:
    client, tracer = _client()
    client.post("/api/messages", json={"text": SENTENCE})
    assert client.post("/api/messages", json={"text": "হ্যাঁ", "turn": "b-1"}).status_code == 500
    assert len(tracer.records) == 2
    assert tracer.records[-1].fields["outcome"] == "write_failed"


def test_stale_tap_is_one_record() -> None:
    client, tracer = _client()
    assert client.post("/api/messages", json={"text": "হ্যাঁ", "turn": "b-9"}).status_code == 409
    assert [r.fields["outcome"] for r in tracer.records] == ["stale_tap"]


def test_edge_refusal_before_the_turn_is_still_one_record() -> None:
    client, tracer = _client()
    assert client.post("/api/messages", json={"text": "  "}).status_code == 422
    assert [r.fields["outcome"] for r in tracer.records] == ["text_empty"]

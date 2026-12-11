"""Each turn's trace says whether the message was typed or spoken."""

from bakikhata.application.ports import Transcript
from bakikhata.application.session import Message
from bakikhata.domain.conversation.intent import Intent
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.trace_view import trace_out
from bakikhata.interface.api.turn_trace import trace_sink
from bakikhata.interface.api.turns import TurnRecord
from tests.application.shop_fixtures import make_shop
from tests.fakes.intent_model import FakeIntentModel, said
from tests.fakes.speech_to_text import FakeSpeech
from tests.fakes.tracer import RecordingTracer

SENTENCE = "করিম পাঁচশ টাকা বাকি নিল"


def _source_of_one_turn(message: Message | None) -> object:
    tracer = RecordingTracer()
    conversation = Conversation(ModelLock(), "b", tracer)
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    if message is None:
        conversation.listen(b"audio", FakeSpeech(Transcript(SENTENCE, 0.9)), shop)
    else:
        conversation.take(message, shop)
    (record,) = tracer.records
    return record.fields.get("source")


def test_a_typed_message_is_traced_as_text() -> None:
    assert _source_of_one_turn(Message(SENTENCE)) == "text"


def test_a_transcript_sent_from_the_mic_is_traced_as_voice() -> None:
    assert _source_of_one_turn(Message(SENTENCE, "voice")) == "voice"


def test_raw_audio_is_traced_as_voice() -> None:
    assert _source_of_one_turn(None) == "voice"


def test_source_is_left_out_when_unknown() -> None:
    tracer = RecordingTracer()
    trace_sink(tracer)(TurnRecord("messages", "do", 1))
    assert "source" not in tracer.records[0].fields


def test_the_monitoring_view_shows_the_source() -> None:
    tracer = RecordingTracer()
    trace_sink(tracer)(TurnRecord("messages", "do", 1, source="voice"))
    trace_sink(tracer)(TurnRecord("messages", "do", 1))
    voice, unknown = trace_out(tracer.records).records
    assert voice.source == "voice"
    assert unknown.source is None

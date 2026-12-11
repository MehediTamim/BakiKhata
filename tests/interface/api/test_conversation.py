# ruff: noqa: S105 - "b-0" is a tap token, not a password
"""Conversation: one Session, the model lock around the whole turn, one trace record per turn."""

from dataclasses import replace

import pytest

from bakikhata.application.errors import KhataWriteFailed, ModelBusy
from bakikhata.application.ports import Attempt, NoSpeech, Transcript
from bakikhata.application.session import Message, Shop
from bakikhata.domain.conversation.dialogue import AwaitingYesNo, Idle
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.conversation.replies import DID_YOU_SAY
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.conversation import Conversation, StaleTap, Turn, Unheard
from tests.application.shop_fixtures import make_shop
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import FakeIntentModel, said
from tests.fakes.speech_to_text import FakeSpeech
from tests.fakes.tracer import RecordingTracer

SENTENCE = "করিমের ৫০০ টাকা বাকি"


def _conversation(lock: ModelLock | None = None) -> tuple[Conversation, RecordingTracer]:
    tracer = RecordingTracer()
    return Conversation(lock or ModelLock(), "b", tracer), tracer


def _credit_model() -> FakeIntentModel:
    return FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"))


def _lines(shop: Shop) -> int:
    return len(shop.store.load().khata.lines)


class _FailsOnce:
    """The in-memory store, but the first append fails, as a full disk would."""

    def __init__(self) -> None:
        self._inner = InMemoryKhata()
        self._failed = False

    def load(self):  # type: ignore[no-untyped-def]
        return self._inner.load()

    def append(self, lines):  # type: ignore[no-untyped-def]
        if not self._failed:
            self._failed = True
            raise KhataWriteFailed("disk full (test)")
        self._inner.append(lines)


class _LockProbe:
    """A model that checks, while it runs, that the model lock is held."""

    def __init__(self, lock: ModelLock) -> None:
        self._lock = lock
        self.held = False

    def read_intent(self, text: str, attempt: Attempt) -> IntentProposal:
        with pytest.raises(ModelBusy), self._lock.hold():
            pass
        self.held = True
        return said(Intent.ADD_CREDIT, "করিম")


def test_take_replaces_the_session_and_advances_the_token() -> None:
    conversation, _ = _conversation()
    shop = make_shop(_credit_model())
    assert conversation.token == "b-0"
    turn = conversation.take(Message(SENTENCE), shop)
    assert isinstance(conversation.session.dialogue, AwaitingYesNo)
    assert conversation.token == "b-1"
    assert turn.token == "b-1"


def test_stale_tap_raises_and_runs_nothing() -> None:
    conversation, _ = _conversation()
    model = FakeIntentModel()
    with pytest.raises(StaleTap):
        conversation.take(Message("হ্যাঁ"), make_shop(model), tap="b-7")
    assert model.calls == []
    assert isinstance(conversation.session.dialogue, Idle)
    assert conversation.token == "b-0"


def test_current_tap_is_accepted() -> None:
    conversation, _ = _conversation()
    shop = make_shop(_credit_model())
    conversation.take(Message(SENTENCE), shop)
    conversation.take(Message("হ্যাঁ"), shop, tap="b-1")
    assert _lines(shop) == 1
    assert conversation.token == "b-2"


def test_failure_inside_take_keeps_the_session() -> None:
    conversation, _ = _conversation()
    shop = make_shop(_credit_model(), store=_FailsOnce())
    conversation.take(Message(SENTENCE), shop)
    with pytest.raises(KhataWriteFailed):
        conversation.take(Message("হ্যাঁ"), shop, tap="b-1")
    assert isinstance(conversation.session.dialogue, AwaitingYesNo)
    assert conversation.token == "b-1"
    conversation.take(Message("হ্যাঁ"), shop, tap="b-1")
    assert _lines(shop) == 1


def test_take_holds_the_model_lock() -> None:
    lock = ModelLock()
    conversation, _ = _conversation(lock)
    probe = _LockProbe(lock)
    conversation.take(Message(SENTENCE), make_shop(probe))
    assert probe.held


def test_busy_lock_raises_model_busy_and_keeps_the_session() -> None:
    lock = ModelLock()
    conversation, tracer = _conversation(lock)
    with lock.hold(), pytest.raises(ModelBusy):
        conversation.take(Message(SENTENCE), make_shop(_credit_model()))
    assert conversation.token == "b-0"
    assert tracer.records == []


def test_listen_binds_voice_source_and_confidence() -> None:
    conversation, _ = _conversation()
    model = _credit_model()
    speech = FakeSpeech(Transcript("করিম পাঁচশ টাকা বাকি নিল", 0.42))
    shop = replace(make_shop(model), settings=Settings(asr_min_confidence=0.5))
    turn = conversation.listen(b"audio", speech, shop)
    assert isinstance(turn, Turn)
    assert turn.heard == "করিম পাঁচশ টাকা বাকি নিল"
    # the prefix is on session.prompt, not on Reply.text
    assert conversation.session.prompt.startswith(DID_YOU_SAY)
    assert [text for text, _ in model.calls] == ["করিম পাঁচশ টাকা বাকি নিল"]


def test_listen_silence_is_unheard_and_keeps_the_token() -> None:
    conversation, tracer = _conversation()
    result = conversation.listen(b"audio", FakeSpeech(NoSpeech()), make_shop())
    assert isinstance(result, Unheard)
    assert result.token == "b-0"
    assert conversation.token == "b-0"
    last = tracer.last()
    assert last is not None
    assert (last.kind, last.fields["outcome"]) == ("voice", "ask")


def test_listen_holds_one_lock_around_speech_and_the_message() -> None:
    lock = ModelLock()
    conversation, _ = _conversation(lock)
    probe = _LockProbe(lock)
    speech = FakeSpeech(Transcript("করিম পাঁচশ টাকা বাকি নিল", 0.9))
    conversation.listen(b"audio", speech, make_shop(probe))
    assert probe.held


def test_each_turn_is_one_trace_record_without_text() -> None:
    conversation, tracer = _conversation()
    conversation.take(Message(SENTENCE), make_shop(_credit_model()))
    assert [r.kind for r in tracer.records] == ["messages"]
    record = tracer.records[0]
    assert record.fields["outcome"] == "do"
    assert "elapsed_ms" in record.fields
    assert all(SENTENCE not in str(value) for value in record.fields.values())


def test_a_turn_record_carries_the_text_length_not_the_text() -> None:
    conversation, tracer = _conversation()
    conversation.take(Message(SENTENCE), make_shop(_credit_model()))
    assert tracer.records[0].fields["text_chars"] == len(SENTENCE)


def test_a_voice_turn_record_carries_the_transcript_length() -> None:
    conversation, tracer = _conversation()
    heard = "করিম পাঁচশ টাকা বাকি নিল"
    conversation.listen(b"a", FakeSpeech(Transcript(heard, 0.9)), make_shop(_credit_model()))
    assert tracer.records[0].fields["text_chars"] == len(heard)


def test_the_turn_trace_carries_the_decision_facts_and_no_text() -> None:
    conversation, tracer = _conversation()
    shop = make_shop(_credit_model())
    conversation.take(Message(SENTENCE), shop)
    conversation.take(Message("হ্যাঁ"), shop)

    asked, written = (record.fields for record in tracer.records)
    assert asked["intent"] == "add_credit"
    assert (asked["direction"], asked["amount_kind"], asked["awaiting"]) == (
        "credit", "one", "yes_no",
    )  # fmt: skip
    assert "wrote" not in asked
    assert (written["answering"], written["wrote"]) == (True, True)
    assert all(SENTENCE not in str(v) for v in asked.values())

"""The cascade: rules answer clear sentences without the model, everything else goes to it."""

import pytest

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut, ModelUnavailable
from bakikhata.application.intent.cascade import Cascade
from bakikhata.application.ports import Attempt, IntentModel
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.language.normalize import normalize
from tests.fakes.intent_model import FakeIntentModel, said
from tests.fakes.tracer import RecordingTracer

_CLEAR = normalize("জবা ৩০০ টাকা বাকি নিল")
_UNUSUAL = normalize("করিম পাঁচশো টাকা বাকি নিল")


def test_confident_rules_answer_without_the_model() -> None:
    model = FakeIntentModel()

    proposal = Cascade(model, RecordingTracer()).read_intent(_CLEAR, Attempt.FIRST)

    assert proposal == IntentProposal(Intent.ADD_CREDIT, "জবা", "300", Tier.RULES)
    assert model.calls == []


def test_abstained_rules_pass_the_same_text_and_attempt() -> None:
    reply = said(Intent.ADD_CREDIT, "করিম", "পাঁচশো")
    model = FakeIntentModel(reply)

    proposal = Cascade(model, RecordingTracer()).read_intent(_UNUSUAL, Attempt.FIRST)

    assert proposal == reply
    assert model.calls == [(_UNUSUAL, Attempt.FIRST)]


def test_retry_goes_straight_to_the_model() -> None:
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "জবা", "300"))
    tracer = RecordingTracer()

    Cascade(model, tracer).read_intent(_CLEAR, Attempt.RETRY)

    assert model.calls == [(_CLEAR, Attempt.RETRY)]
    assert [r.kind for r in tracer.records] == []


@pytest.mark.parametrize(
    "error",
    [ModelUnavailable("x"), ModelTimedOut("x"), ModelReplyInvalid("x")],
    ids=["down", "slow", "invalid"],
)
def test_model_errors_pass_through(error: Exception) -> None:
    cascade = Cascade(FakeIntentModel(error), RecordingTracer())

    with pytest.raises(type(error)) as raised:
        cascade.read_intent(_UNUSUAL, Attempt.FIRST)

    assert raised.value is error


def test_model_down_still_answers_rules() -> None:
    model = FakeIntentModel(ModelUnavailable("down"))

    proposal = Cascade(model, RecordingTracer()).read_intent(_CLEAR, Attempt.FIRST)

    assert proposal.tier is Tier.RULES
    assert model.calls == []


def test_rules_span_notes_the_outcome() -> None:
    tracer = RecordingTracer()
    cascade = Cascade(FakeIntentModel(said(Intent.ADD_CREDIT)), tracer)

    with tracer.request("message"):
        cascade.read_intent(_CLEAR, Attempt.FIRST)
    with tracer.request("message"):
        cascade.read_intent(_UNUSUAL, Attempt.FIRST)

    answered, abstained = (r.spans[0] for r in tracer.records)
    assert answered.name == abstained.name == "router.rules"
    assert dict(answered.fields) == {
        "outcome": "answered",
        "pattern": "credit.took.bn",
        "reason": None,
    }
    assert dict(abstained.fields) == {"outcome": "abstained", "pattern": None, "reason": "no_match"}


def test_cascade_is_an_intent_model() -> None:
    model: IntentModel = Cascade(FakeIntentModel(), RecordingTracer())

    assert model is not None

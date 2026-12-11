"""take_message with the cascade as Shop.model: rules turns need no model, others ask on failure."""

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable
from bakikhata.application.intent.cascade import Cascade
from bakikhata.application.session import Message, Reply, Session, Shop
from bakikhata.application.take_message import take_message
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingYesNo
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.khata.entry import Entry, Tier
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import KARIM, make_shop
from tests.fakes.intent_model import FakeIntentModel
from tests.fakes.tracer import RecordingTracer

RULES_SENTENCE = "করিম ৫০০ টাকা বাকি নিল"
UNUSUAL_SENTENCE = "করিম পাঁচশো টাকা বাকি নিল"


def _shop(model: FakeIntentModel) -> Shop:
    return make_shop(Cascade(model, RecordingTracer()))


def _say(shop: Shop, text: str, session: Session | None = None) -> Reply:
    return take_message(Message(text), session or Session(), shop)


def test_rules_turn_reads_back_without_a_model_call() -> None:
    model = FakeIntentModel()
    reply = _say(_shop(model), RULES_SENTENCE)
    assert reply.behaviour is Behaviour.DO
    assert reply.why.tier is Tier.RULES
    assert isinstance(reply.session.dialogue, AwaitingYesNo)
    assert (reply.label.intent, reply.label.customer) == (Intent.ADD_CREDIT, KARIM)
    assert reply.label.amount == Taka(500)
    assert model.calls == []


def test_yes_after_a_rules_read_back_writes_tier_rules() -> None:
    shop = _shop(FakeIntentModel())
    first = _say(shop, RULES_SENTENCE)
    _say(shop, "হ্যাঁ", first.session)
    entries = [x for x in shop.store.load().khata.lines if isinstance(x, Entry)]
    assert [e.tier for e in entries] == [Tier.RULES]


def test_model_down_rules_still_answer_and_others_ask() -> None:
    shop = _shop(FakeIntentModel(ModelUnavailable("down")))
    assert _say(shop, RULES_SENTENCE).behaviour is Behaviour.DO
    reply = _say(shop, UNUSUAL_SENTENCE)
    assert (reply.behaviour, reply.label.ask_for) == (Behaviour.ASK, AskField.INTENT)
    assert reply.why.model_failure == "unavailable"


def test_timeout_after_rules_abstain_asks() -> None:
    reply = _say(_shop(FakeIntentModel(ModelTimedOut("slow"))), UNUSUAL_SENTENCE)
    assert (reply.behaviour, reply.label.ask_for) == (Behaviour.ASK, AskField.INTENT)
    assert reply.why.model_failure == "timeout"

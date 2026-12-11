"""take_message(): the one entry point; routes a sentence or answers a waiting dialogue."""

from datetime import datetime

import pytest

from bakikhata.application.errors import KhataWriteFailed, ModelReplyInvalid, ModelUnavailable
from bakikhata.application.session import Message, Reply, Session, Shop
from bakikhata.application.take_message import take_message
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingYesNo, Idle
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.replies import DECLINE, NOTHING_TODAY, ask, written
from bakikhata.domain.conversation.replies_changes import TORN_NOTICE
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import CREDIT, DHAKA, KARIM, NOON, make_shop, seeded
from tests.fakes.clock import FixedClock
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import FakeIntentModel, said

CREDIT_SENTENCE = "করিমের ৫০০ টাকা বাকি"


def _lines(shop: Shop) -> int:
    return len(shop.store.load().khata.lines)


def _say(shop: Shop, text: str, session: Session | None = None) -> Reply:
    return take_message(Message(text), session or Session(), shop)


def test_credit_then_yes_writes_one_line() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    first = _say(shop, CREDIT_SENTENCE)
    second = _say(shop, "হ্যাঁ", first.session)
    assert _lines(shop) == 1
    assert second.text == written("করিম", CREDIT, Taka(500))
    assert isinstance(second.session.dialogue, Idle)
    assert second.behaviour is Behaviour.DO


def test_nothing_written_before_yes() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    reply = _say(shop, CREDIT_SENTENCE)
    assert isinstance(reply.session.dialogue, AwaitingYesNo)
    assert _lines(shop) == 0


def test_pronoun_turn_uses_the_written_customer() -> None:
    clock = FixedClock(NOON)
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"), said(Intent.ADD_CREDIT, "ওর"))
    shop = make_shop(model, clock=clock)
    first = _say(shop, "করিমের ৩০০ টাকা বাকি লেখো")
    _say(shop, "হ্যাঁ", first.session)
    clock.advance(30)
    reply = _say(shop, "ওর ২০০ টাকা বাকি লেখো")
    assert (reply.label.customer, reply.label.amount) == (KARIM, Taka(200))


def test_torn_tail_sets_the_notice() -> None:
    store = InMemoryKhata(torn_tail_bytes=9)
    shop = make_shop(FakeIntentModel(said(Intent.BALANCE, "করিম")), store)
    assert _say(shop, "করিমের বাকি কত?").notice == TORN_NOTICE


def test_no_torn_tail_means_no_notice() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.BALANCE, "করিম")))
    assert _say(shop, "করিমের বাকি কত?").notice is None


def test_invalid_twice_asks_intent() -> None:
    model = FakeIntentModel(ModelReplyInvalid(), ModelReplyInvalid())
    reply = _say(make_shop(model), "কিছু একটা")
    assert reply.behaviour is Behaviour.ASK
    assert reply.text == ask(AskField.INTENT)
    assert reply.why.model_failure == "invalid"
    assert len(model.calls) == 2


def test_model_down_asks_intent_once() -> None:
    model = FakeIntentModel(ModelUnavailable())
    reply = _say(make_shop(model), CREDIT_SENTENCE)
    assert (reply.behaviour, reply.text) == (Behaviour.ASK, ask(AskField.INTENT))
    assert reply.why.model_failure == "unavailable"
    assert len(model.calls) == 1


def test_wall_budget_skips_retry() -> None:
    clock = FixedClock(NOON)
    model = FakeIntentModel(ModelReplyInvalid(), clock=clock, takes_s=11)
    reply = _say(make_shop(model, clock=clock), CREDIT_SENTENCE)
    assert reply.why.model_failure == "wall"
    assert len(model.calls) == 1


def test_other_declines() -> None:
    reply = _say(make_shop(FakeIntentModel(said(Intent.OTHER))), "আজকের আবহাওয়া কেমন")
    assert (reply.behaviour, reply.text) == (Behaviour.DECLINE, DECLINE)
    assert reply.label.intent is Intent.OTHER
    assert isinstance(reply.session.dialogue, Idle)


def test_unclear_asks_intent() -> None:
    reply = _say(make_shop(FakeIntentModel(said(Intent.UNCLEAR))), "করিম")
    assert (reply.behaviour, reply.text) == (Behaviour.ASK, ask(AskField.INTENT))


def test_write_failure_raises_and_saves_nothing() -> None:
    store = InMemoryKhata(fail_appends=True)
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")), store)
    first = _say(shop, CREDIT_SENTENCE)
    with pytest.raises(KhataWriteFailed):
        _say(shop, "হ্যাঁ", first.session)
    assert _lines(shop) == 0


def test_restart_drops_the_draft() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.UNCLEAR)))
    reply = _say(shop, "হ্যাঁ", Session())
    assert _lines(shop) == 0
    assert reply.behaviour is Behaviour.ASK


def test_undo_confirmed_after_midnight_writes_nothing() -> None:
    late = datetime(2026, 12, 11, 23, 59, 30, tzinfo=DHAKA)
    clock = FixedClock(late)
    store = InMemoryKhata()
    seeded(store, (KARIM, CREDIT, 200, late))
    shop = make_shop(FakeIntentModel(said(Intent.UNDO_LAST)), store, clock=clock)
    proposed = _say(shop, "undo")
    clock.advance(60)
    done = _say(shop, "হ্যাঁ", proposed.session)
    assert done.text == NOTHING_TODAY
    assert _lines(shop) == 1


def test_a_turn_that_answers_a_waiting_dialogue_is_traced_as_answering() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    first = _say(shop, CREDIT_SENTENCE)
    second = _say(shop, "হ্যাঁ", first.session)
    assert (first.why.answering, first.why.wrote) == (False, False)
    assert (second.why.answering, second.why.wrote) == (True, True)


def test_a_no_answer_is_answering_but_writes_nothing() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    first = _say(shop, CREDIT_SENTENCE)
    second = _say(shop, "না", first.session)
    assert (second.why.answering, second.why.wrote) == (True, False)

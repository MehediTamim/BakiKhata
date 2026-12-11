"""ask_reply() and awaiting_yes(): the dialogue state a question or a read-back leaves behind."""

from bakikhata.application.asking import ask_reply, awaiting_yes
from bakikhata.application.session import Message, Request, origin_of, request_for
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingField, AwaitingYesNo, Idle
from bakikhata.domain.conversation.draft import AskField, Draft, NewEntry
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import PendingCustomer, PendingEntry
from bakikhata.domain.conversation.replies import ask
from bakikhata.domain.conversation.replies_changes import RESTATE
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import (
    BORO_RAHIM,
    CHOTO_RAHIM,
    CREDIT,
    KARIM,
    ROSTER,
    make_shop,
)


def _request(text: str = "করিমের বাকি", source: str = "text", conf: float | None = None) -> Request:
    shop = make_shop()
    message = Message(text, "voice" if source == "voice" else "text", conf)
    return request_for(message, shop, shop.store.load().khata)


def _pending(request: Request, amount: Taka | None = None) -> PendingEntry:
    origin = origin_of(request, Tier.RULES)
    return PendingEntry(Intent.ADD_CREDIT, KARIM, CREDIT, amount, origin)


def test_ask_reply_amount_keeps_a_pending_and_spends_the_followup() -> None:
    request = _request()
    pending = _pending(request)
    reply = ask_reply(request, pending, AskFor(AskField.AMOUNT), 0)
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert (state.field, state.followups_used, state.pending) == (AskField.AMOUNT, 1, pending)
    assert reply.behaviour is Behaviour.ASK
    assert reply.text == ask(AskField.AMOUNT) == reply.session.prompt
    assert reply.label.ask_for is AskField.AMOUNT


def test_ask_reply_one_entry_goes_idle() -> None:
    request = _request()
    reply = ask_reply(request, _pending(request), AskFor(AskField.ONE_ENTRY), 0)
    assert reply.session.dialogue == Idle()
    assert reply.behaviour is Behaviour.ASK
    assert reply.label.ask_for is AskField.ONE_ENTRY


def test_ask_reply_intent_goes_idle_with_no_intent_in_the_label() -> None:
    request = _request()
    reply = ask_reply(request, _pending(request), AskFor(AskField.INTENT), 0)
    assert reply.session.dialogue == Idle()
    assert reply.label.intent is None


def test_second_spending_ask_restates_and_goes_idle() -> None:
    request = _request()
    reply = ask_reply(request, _pending(request), AskFor(AskField.AMOUNT), 1)
    assert reply.text == RESTATE
    assert reply.session.dialogue == Idle()
    assert reply.behaviour is Behaviour.ASK
    assert reply.label.ask_for is AskField.AMOUNT


def test_free_ask_still_asks_after_the_followup_is_used() -> None:
    request = _request()
    pending = PendingCustomer("নাসরিন", None, origin_of(request, Tier.RULES))
    reply = ask_reply(request, pending, AskFor(AskField.CATEGORY), 1)
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert state.followups_used == 1
    assert reply.label.intent is Intent.ADD_CUSTOMER
    assert reply.label.new_customer_name == "নাসরিন"


def test_which_customer_lists_the_candidates_by_distinct_names() -> None:
    request = _request()
    candidates = (ROSTER[1], ROSTER[2])
    pending = _pending(request, Taka(500))
    reply = ask_reply(request, pending, AskFor(AskField.WHICH_CUSTOMER, candidates), 0)
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert state.choices is not None
    assert {c.id for c in state.choices.customers} == {BORO_RAHIM, CHOTO_RAHIM}
    assert "বড় রহিম" in reply.text
    assert "ছোট রহিম" in reply.text
    assert reply.label.amount == Taka(500)


def test_customer_ask_may_name_anyone_in_the_book() -> None:
    request = _request()
    reply = ask_reply(request, _pending(request), AskFor(AskField.CUSTOMER), 0)
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert state.choices == request.book


def test_label_customer_is_the_pendings() -> None:
    request = _request()
    reply = ask_reply(request, _pending(request), AskFor(AskField.AMOUNT), 0)
    assert reply.label.customer == KARIM
    assert reply.label.intent is Intent.ADD_CREDIT


def test_direction_ask_leaves_intent_unlabelled() -> None:
    request = _request()
    reply = ask_reply(request, _pending(request, Taka(500)), AskFor(AskField.DIRECTION), 0)
    assert reply.label.intent is None
    assert reply.label.amount is None


def _draft(request: Request) -> Draft:
    return Draft(
        "d1", NewEntry(KARIM, CREDIT, Taka(500)), request.message.text, "text", request.now
    )


def test_awaiting_yes_text_has_no_prefix() -> None:
    request = _request()
    session = awaiting_yes(request, _draft(request), "পড়ে শোনানো। হ্যাঁ?", 0)
    assert session.prompt == "পড়ে শোনানো। হ্যাঁ?"
    assert session.dialogue == AwaitingYesNo(_draft(request), request.now, 0)


def test_awaiting_yes_prefixes_voice() -> None:
    request = _request("করিমের পাঁচশো", "voice", 0.5)
    session = awaiting_yes(request, _draft(request), "পড়ে শোনানো। হ্যাঁ?", 1)
    assert session.prompt.startswith("আপনি কি বললেন")
    assert "করিমের পাঁচশো" in session.prompt
    assert session.prompt.endswith("পড়ে শোনানো। হ্যাঁ?")
    assert isinstance(session.dialogue, AwaitingYesNo)
    assert session.dialogue.followups_used == 1

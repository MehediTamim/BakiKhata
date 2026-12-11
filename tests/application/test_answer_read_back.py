"""answer_read_back(): every outcome of a reply to a waiting read-back or field question."""

from bakikhata.application.session import Message, Reply, Session, Shop
from bakikhata.application.take_message import take_message
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingField, AwaitingYesNo, Idle
from bakikhata.domain.conversation.draft import AskField, NewEntry
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.replies import (
    DRAFT_CANCELLED,
    QUESTION_EXPIRED,
    ask,
    read_back,
    written,
)
from bakikhata.domain.conversation.replies_changes import ALREADY_WRITTEN, REJECTED
from bakikhata.domain.khata.entry import CustomerAdded
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import CREDIT, KARIM, NOON, make_shop, seeded
from tests.fakes.clock import FixedClock
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import FakeIntentModel, said

SENTENCE = "করিমের ৫০০ টাকা বাকি"


def _say(shop: Shop, text: str, session: Session | None = None) -> Reply:
    return take_message(Message(text), session or Session(), shop)


def _lines(shop: Shop) -> int:
    return len(shop.store.load().khata.lines)


def _waiting(model: FakeIntentModel, clock: FixedClock | None = None) -> tuple[Shop, Reply]:
    store = InMemoryKhata()
    seeded(store, (KARIM, CREDIT, 800, NOON))
    shop = make_shop(model, store, clock=clock)
    return shop, _say(shop, SENTENCE)


def test_no_cancels_and_writes_nothing() -> None:
    shop, first = _waiting(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    reply = _say(shop, "না", first.session)
    assert reply.text == REJECTED
    assert isinstance(reply.session.dialogue, Idle)
    assert _lines(shop) == 1


def test_no_with_amount_rereads_then_yes_writes_new_amount() -> None:
    shop, first = _waiting(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    again = _say(shop, "না, ৬০০", first.session)
    assert again.text == read_back("করিম", CREDIT, Taka(600), Taka(800), Taka(1400))
    state = again.session.dialogue
    assert isinstance(state, AwaitingYesNo)
    assert state.followups_used == 1  # counted once, not twice
    assert _lines(shop) == 1
    _say(shop, "হ্যাঁ", again.session)
    last = shop.store.load().khata.lines[-1]
    assert getattr(last, "amount", None) == Taka(600)


def test_questioning_yes_repeats_the_prompt() -> None:
    shop, first = _waiting(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    reply = _say(shop, "জি?", first.session)
    assert reply.text == first.session.prompt
    assert reply.session == first.session
    assert _lines(shop) == 1


def test_expired_yes_says_cancelled_without_model_call() -> None:
    clock = FixedClock(NOON)
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"))
    shop, first = _waiting(model, clock)
    clock.advance(121)
    reply = _say(shop, "হ্যাঁ", first.session)
    assert reply.text == f"{QUESTION_EXPIRED}; আবার বলুন"
    assert len(model.calls) == 1
    assert _lines(shop) == 1


def test_expired_sentence_cancels_then_routes() -> None:
    clock = FixedClock(NOON)
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"), said(Intent.BALANCE, "করিম"))
    shop, first = _waiting(model, clock)
    clock.advance(121)
    reply = _say(shop, "করিমের বাকি কত?", first.session)
    assert reply.text.startswith(QUESTION_EXPIRED)
    assert len(model.calls) == 2


def test_question_while_draft_waits_then_yes_writes_the_draft() -> None:
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"), said(Intent.BALANCE, "ফাতেমা"))
    shop, first = _waiting(model)
    answered = _say(shop, "ফাতেমার বাকি কত?", first.session)
    assert answered.text.endswith(first.session.prompt)
    assert answered.session == first.session
    assert answered.label.intent is Intent.BALANCE
    _say(shop, "হ্যাঁ", answered.session)
    assert _lines(shop) == 2


def test_non_answer_cancels_and_routes_with_one_model_call() -> None:
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"), said(Intent.OTHER))
    shop, first = _waiting(model)
    reply = _say(shop, "আজকের আবহাওয়া কেমন", first.session)
    assert reply.text.startswith(DRAFT_CANCELLED)
    assert reply.behaviour is Behaviour.DECLINE
    assert len(model.calls) == 2
    assert _lines(shop) == 1


def test_missing_amount_filled_then_yes_writes() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    asked = _say(shop, "করিমের বাকি লেখো")
    assert isinstance(asked.session.dialogue, AwaitingField)
    assert asked.session.dialogue.field is AskField.AMOUNT
    read = _say(shop, "৩০০", asked.session)
    assert isinstance(read.session.dialogue, AwaitingYesNo)
    done = _say(shop, "হ্যাঁ", read.session)
    assert done.text == written("করিম", CREDIT, Taka(300))


def test_same_yes_twice_writes_once() -> None:
    shop, first = _waiting(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    _say(shop, "হ্যাঁ", first.session)
    again = _say(shop, "হ্যাঁ", first.session)
    assert again.text == ALREADY_WRITTEN
    assert _lines(shop) == 2


def test_unknown_name_add_flow_then_resumes_the_entry() -> None:
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "জামাল"), said(Intent.ADD_CREDIT, "জামাল"))
    shop = make_shop(model)
    offer = _say(shop, "জামালের ৫০০ টাকা বাকি")
    assert offer.label.ask_for is AskField.NEW_CUSTOMER
    category = _say(shop, "হ্যাঁ", offer.session)
    assert category.label.ask_for is AskField.CATEGORY
    customer = _say(shop, "নতুন", category.session)
    assert customer.session.resume == "জামালের ৫০০ টাকা বাকি"
    done = _say(shop, "হ্যাঁ", customer.session)
    lines = shop.store.load().khata.lines
    assert len(lines) == 1
    assert isinstance(lines[0], CustomerAdded)
    state = done.session.dialogue
    assert isinstance(state, AwaitingYesNo)
    assert isinstance(state.draft.proposal, NewEntry)
    assert state.draft.proposal.amount == Taka(500)
    assert done.text.startswith(ALREADY_WRITTEN)
    assert len(model.calls) == 2


def test_new_customer_declined_goes_idle() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "জামাল")))
    offer = _say(shop, "জামালের ৫০০ টাকা বাকি")
    reply = _say(shop, "না", offer.session)
    assert reply.text == REJECTED
    assert reply.session == Session()


def test_undo_then_yes_writes_a_reversal() -> None:
    store = InMemoryKhata()
    seeded(store, (KARIM, CREDIT, 200, NOON))
    shop = make_shop(FakeIntentModel(said(Intent.UNDO_LAST)), store)
    proposed = _say(shop, "undo")
    done = _say(shop, "হ্যাঁ", proposed.session)
    assert _lines(shop) == 2
    assert done.behaviour is Behaviour.DO
    assert isinstance(done.session.dialogue, Idle)


def test_ask_text_matches_the_catalogue() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিম")))
    assert _say(shop, "করিমের বাকি লেখো").text == ask(AskField.AMOUNT)


def test_ambiguous_question_while_which_customer_waits_shows_the_question_once() -> None:
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "রহিম", "৫০০"), said(Intent.BALANCE, "রহিম"))
    shop = make_shop(model, InMemoryKhata())
    first = _say(shop, "রহিম ৫০০ টাকা বাকি নিল")
    again = _say(shop, "রহিমের কত বাকি?", first.session)
    assert again.text.count(first.session.prompt) == 1

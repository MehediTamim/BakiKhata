"""After a field is answered, the sentence checks run again on the original sentence (issue 1):
a name confirm or a customer pick must not lose a per-unit price or a two-amount stop."""

from bakikhata.application.session import Message, Reply, Session, Shop
from bakikhata.application.take_message import take_message
from bakikhata.domain.conversation.dialogue import AwaitingField, Idle
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.replies_changes import RESTATE
from tests.application.shop_fixtures import make_shop
from tests.fakes.intent_model import FakeIntentModel, said


def _say(shop: Shop, text: str, session: Session | None = None) -> Reply:
    return take_message(Message(text), session or Session(), shop)


def _lines(shop: Shop) -> int:
    return len(shop.store.load().khata.lines)


def test_name_confirm_does_not_lose_the_per_unit_check() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "করিণ")))
    asked = _say(shop, "করিণ নিল পাঁচ কেজি চাল ষাট টাকা করে")
    assert isinstance(asked.session.dialogue, AwaitingField)
    assert asked.session.dialogue.field is AskField.CONFIRM_NAME
    after = _say(shop, "হ্যাঁ", asked.session)
    # The one follow-up is spent on the name, so the total becomes a restate: never a ৳60 read-back.
    assert (after.text, after.label.ask_for) == (RESTATE, AskField.TOTAL)
    assert isinstance(after.session.dialogue, Idle)
    assert _lines(shop) == 0


def test_customer_pick_does_not_lose_the_two_amounts_check() -> None:
    shop = make_shop(FakeIntentModel(said(Intent.ADD_CREDIT, "রহিম")))
    asked = _say(shop, "রহিম ২০০ ৩০০ টাকা বাকি নিল")
    assert isinstance(asked.session.dialogue, AwaitingField)
    assert asked.session.dialogue.field is AskField.WHICH_CUSTOMER
    after = _say(shop, "বড় রহিম", asked.session)
    assert (after.text, after.label.ask_for) == (RESTATE, AskField.ONE_ENTRY)
    assert isinstance(after.session.dialogue, Idle)
    assert _lines(shop) == 0

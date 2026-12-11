"""answer_question(): balance, dues, today's summary and reminder, all read-only and idle."""

from datetime import timedelta

from bakikhata.application.answer_question import answer_question
from bakikhata.application.session import Message, Reply, request_for
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import Idle
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import read
from bakikhata.domain.conversation.replies import ask, balance_reply, no_dues
from bakikhata.domain.conversation.replies_reads import DueRow, day_summary, dues_list, reminder
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import (
    BORO_RAHIM,
    CREDIT,
    FATEMA,
    KARIM,
    NOON,
    PAYMENT,
    make_shop,
    seeded,
)
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import said

EARLIER = NOON - timedelta(minutes=30)
JUST_NOW = NOON - timedelta(seconds=30)  # inside the follow-up window


def _answer(
    text: str, intent: Intent, rows: tuple[tuple[object, ...], ...] = (), customer_text: str = ""
) -> Reply:
    store = InMemoryKhata()
    seeded(store, *rows)  # type: ignore[arg-type]
    shop = make_shop(store=store)
    request = request_for(Message(text), shop, store.load().khata)
    return answer_question(request, read(text, intent), said(intent, customer_text))


def test_balance_reply_follows_the_sign() -> None:
    owes = _answer("করিমের বাকি কত", Intent.BALANCE, ((KARIM, CREDIT, 500, EARLIER),))
    even = _answer("করিমের বাকি কত", Intent.BALANCE)
    advance = _answer("করিমের বাকি কত", Intent.BALANCE, ((KARIM, PAYMENT, 200, EARLIER),))
    assert owes.text == balance_reply("করিম", Taka(500))
    assert even.text == no_dues("করিম")
    assert advance.text == balance_reply("করিম", Taka(-200))
    assert owes.behaviour is Behaviour.DO
    assert owes.session.dialogue == Idle()
    assert (owes.label.intent, owes.label.customer, owes.label.amount) == (
        Intent.BALANCE,
        KARIM,
        None,
    )


def test_balance_with_pronoun_uses_last_customer() -> None:
    reply = _answer("Show her balance", Intent.BALANCE, ((FATEMA, CREDIT, 300, JUST_NOW),), "her")
    assert reply.text == balance_reply("ফাতেমা", Taka(300))
    assert reply.label.customer == FATEMA
    assert reply.why.customer_source == "context"


def test_balance_for_same_name_asks_which() -> None:
    reply = _answer("রহিমের বাকি কত", Intent.BALANCE)
    assert reply.behaviour is Behaviour.ASK
    assert reply.label.ask_for is AskField.WHICH_CUSTOMER
    assert reply.label.intent is Intent.BALANCE
    assert reply.text == ask(AskField.WHICH_CUSTOMER, ("বড় রহিম", "ছোট রহিম"))
    assert reply.session.dialogue == Idle()


def test_balance_for_unknown_name_asks_customer() -> None:
    reply = _answer("সুমনের বাকি কত", Intent.BALANCE, customer_text="সুমন")
    assert reply.behaviour is Behaviour.ASK
    assert reply.label.ask_for is AskField.CUSTOMER
    assert reply.label.intent is Intent.BALANCE
    assert reply.text == ask(AskField.CUSTOMER)


def test_list_dues_sorted_and_marks_near_limit() -> None:
    rows = ((KARIM, CREDIT, 800, EARLIER), (FATEMA, CREDIT, 4_100, EARLIER))
    reply = _answer("কার কত বাকি", Intent.LIST_DUES, rows)
    expected = dues_list((DueRow("ফাতেমা", Taka(4_100), True), DueRow("করিম", Taka(800), False)))
    assert reply.text == expected
    assert reply.label.intent is Intent.LIST_DUES
    assert reply.label.customer is None


def test_list_dues_when_nobody_owes() -> None:
    assert _answer("কার কত বাকি", Intent.LIST_DUES).text == dues_list(())


def test_list_dues_names_same_name_customers_apart() -> None:
    reply = _answer("কার কত বাকি", Intent.LIST_DUES, ((BORO_RAHIM, CREDIT, 100, EARLIER),))
    assert "বড় রহিম" in reply.text


def test_daily_summary_counts_open_entries() -> None:
    rows = ((KARIM, CREDIT, 500, EARLIER), (KARIM, PAYMENT, 200, EARLIER))
    reply = _answer("আজকের হিসাব", Intent.DAILY_SUMMARY, rows)
    assert reply.text == day_summary(Taka(500), Taka(200), 2)
    assert reply.behaviour is Behaviour.DO


def test_daily_summary_of_an_empty_day() -> None:
    reply = _answer("আজকের হিসাব", Intent.DAILY_SUMMARY)
    assert reply.text == day_summary(Taka(0), Taka(0), 0)


def test_reminder_for_a_debtor_and_no_dues_otherwise() -> None:
    owes = _answer("করিমকে তাগাদা", Intent.REMINDER_DRAFT, ((KARIM, CREDIT, 700, EARLIER),))
    clear = _answer("করিমকে তাগাদা", Intent.REMINDER_DRAFT)
    assert owes.text == reminder("করিম", Taka(700))
    assert clear.text == no_dues("করিম")
    assert owes.label.customer == KARIM

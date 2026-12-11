"""judge() and recheck_entry(): stage B refuses or reads back a complete entry."""

from dataclasses import replace
from datetime import timedelta

from bakikhata.application.judge_entry import judge, recheck_entry
from bakikhata.application.propose_entry import propose_entry
from bakikhata.application.session import Message, Reply, Request, origin_of, request_for
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingYesNo, Idle
from bakikhata.domain.conversation.draft import AskField, Draft, NewEntry
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import PendingEntry
from bakikhata.domain.conversation.reading import read
from bakikhata.domain.conversation.replies import (
    ask,
    no_dues,
    read_back,
    refused_blocked,
    refused_over_cap,
    refused_over_limit,
    settle_read_back,
)
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import (
    CREDIT,
    FATEMA,
    KARIM,
    NOON,
    PAYMENT,
    Row,
    make_shop,
    seeded,
)
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import said

LONG_AGO = NOON - timedelta(days=3)
BABUL = "c05"


def _request(text: str, *recent: Row) -> Request:
    store = InMemoryKhata()
    seeded(store, (KARIM, CREDIT, 800, LONG_AGO), (FATEMA, CREDIT, 1100, LONG_AGO), *recent)
    return request_for(Message(text), make_shop(store=store), store.load().khata)


def _propose(text: str, intent: Intent, customer: str, *recent: Row) -> tuple[Reply, Request]:
    request = _request(text, *recent)
    return propose_entry(request, read(text, intent), said(intent, customer)), request


def _draft(reply: Reply) -> Draft:
    state = reply.session.dialogue
    assert isinstance(state, AwaitingYesNo)
    return state.draft


def test_over_cap_refuses() -> None:
    reply, _ = _propose("করিম ২৫০০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "করিম")
    assert reply.behaviour is Behaviour.REFUSE
    assert reply.text == refused_over_cap(Taka(25000), Taka(20000))
    assert reply.session.dialogue == Idle()
    assert "refuse:over_cap" in reply.why.guards


def test_blocked_credit_refuses_but_payment_reads_back() -> None:
    credit, _ = _propose("বাবুল ৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "বাবুল")
    assert (credit.behaviour, credit.text) == (Behaviour.REFUSE, refused_blocked("বাবুল"))
    payment, _ = _propose("বাবুল ৫০০ টাকা শোধ করল", Intent.ADD_PAYMENT, "বাবুল")
    assert isinstance(payment.session.dialogue, AwaitingYesNo)


def test_over_limit_refuses_with_numbers() -> None:
    reply, _ = _propose("করিম ৪৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "করিম")
    assert reply.behaviour is Behaviour.REFUSE
    assert reply.text == refused_over_limit("করিম", Taka(5000), Taka(800), Taka(4500))


def test_past_date_and_overpayment_share_one_read_back() -> None:
    reply, _ = _propose("করিম ২০০০ টাকা শোধ করল গতকাল", Intent.ADD_PAYMENT, "করিম")
    plain = read_back("করিম", PAYMENT, Taka(2000), Taka(800), Taka(-1200))
    assert reply.behaviour is Behaviour.ASK
    assert reply.label.ask_for is AskField.CONFIRM_DATE
    assert reply.text == f"{ask(AskField.CONFIRM_DATE)} {ask(AskField.CONFIRM_OVERPAYMENT)} {plain}"
    assert isinstance(reply.session.dialogue, AwaitingYesNo)


def test_duplicate_confirms() -> None:
    recent = (KARIM, CREDIT, 500, NOON - timedelta(seconds=20))
    reply, _ = _propose("করিম ৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "করিম", recent)
    assert reply.label.ask_for is AskField.CONFIRM_DUPLICATE
    assert reply.text.startswith(ask(AskField.CONFIRM_DUPLICATE))
    assert isinstance(reply.session.dialogue, AwaitingYesNo)


def test_settle_in_full_takes_the_balance() -> None:
    reply, _ = _propose("করিম পুরো বাকি শোধ করল", Intent.ADD_PAYMENT, "করিম")
    assert reply.text == settle_read_back("করিম", Taka(800))
    assert reply.label.amount == Taka(800)
    assert _draft(reply).proposal == NewEntry(KARIM, PAYMENT, Taka(800))


def test_settle_with_no_dues_writes_nothing() -> None:
    reply, request = _propose("জোবেদা পুরো বাকি শোধ করল", Intent.ADD_PAYMENT, "জোবেদা")
    assert (reply.behaviour, reply.text) == (Behaviour.DO, no_dues("জোবেদা"))
    assert reply.session.dialogue == Idle()
    assert reply.label.amount is None
    assert request.shop.store.load().khata == request.khata


def test_stated_full_amount_uses_settle_wording() -> None:
    reply, _ = _propose("করিম ৮০০ টাকা শোধ করল", Intent.ADD_PAYMENT, "করিম")
    assert reply.text == settle_read_back("করিম", Taka(800))


def test_amount_change_reads_back_with_used_plus_one() -> None:
    reply, request = _propose("করিমের ৫০০ টাকা বাকি", Intent.ADD_CREDIT, "করিম")
    changed = replace(_draft(reply), proposal=NewEntry(KARIM, CREDIT, Taka(600)))
    again = recheck_entry(request, changed, 0)
    assert again.text == read_back("করিম", CREDIT, Taka(600), Taka(800), Taka(1400))
    state = again.session.dialogue
    assert isinstance(state, AwaitingYesNo) and state.followups_used == 1


def test_amount_change_over_limit_refuses() -> None:
    reply, request = _propose("করিমের ৫০০ টাকা বাকি", Intent.ADD_CREDIT, "করিম")
    changed = replace(_draft(reply), proposal=NewEntry(KARIM, CREDIT, Taka(6000)))
    again = recheck_entry(request, changed, 0)
    assert again.behaviour is Behaviour.REFUSE
    assert again.text == refused_over_limit("করিম", Taka(5000), Taka(800), Taka(6000))
    assert again.session.dialogue == Idle()


def test_amount_change_keeps_past_date_warning() -> None:
    reply, request = _propose("করিম ৫০০ টাকা বাকি নিল গতকাল", Intent.ADD_CREDIT, "করিম")
    assert reply.label.ask_for is AskField.CONFIRM_DATE
    changed = replace(_draft(reply), proposal=NewEntry(KARIM, CREDIT, Taka(600)))
    assert recheck_entry(request, changed, 0).label.ask_for is AskField.CONFIRM_DATE


def test_judge_asks_for_a_missing_customer_instead_of_guessing() -> None:
    request = _request("৫০০")
    origin = origin_of(request, Tier.LLM)
    pending = PendingEntry(Intent.ADD_CREDIT, None, CREDIT, Taka(500), origin)
    reply = judge(request, pending, 0)
    assert reply.label.ask_for is AskField.CUSTOMER

"""propose_entry() and continue_entry(): stage A reads a sentence into a pending entry or asks."""

from dataclasses import replace
from datetime import timedelta

from bakikhata.application.asking import ask_reply
from bakikhata.application.propose_entry import continue_entry, propose_entry
from bakikhata.application.session import Message, Reply, Request, origin_of, request_for
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingField, AwaitingYesNo, Idle
from bakikhata.domain.conversation.draft import AskField, NewEntry
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import PendingEntry
from bakikhata.domain.conversation.reading import read
from bakikhata.domain.conversation.replies import ask, read_back
from bakikhata.domain.conversation.replies_changes import RESTATE, did_you_say
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import CREDIT, FATEMA, KARIM, NOON, make_shop, seeded
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import said

LONG_AGO = NOON - timedelta(days=3)


def _request(text: str, message: Message | None = None) -> Request:
    store = InMemoryKhata()
    seeded(store, (KARIM, CREDIT, 800, LONG_AGO), (FATEMA, CREDIT, 1100, LONG_AGO))
    return request_for(message or Message(text), make_shop(store=store), store.load().khata)


def _propose(text: str, intent: Intent, customer: str = "") -> tuple[Reply, Request]:
    request = _request(text)
    return propose_entry(request, read(text, intent), said(intent, customer)), request


def _asked(reply: Reply) -> AwaitingField:
    assert isinstance(reply.session.dialogue, AwaitingField)
    return reply.session.dialogue


def test_clean_credit_reads_back_before_and_after() -> None:
    reply, request = _propose("করিমের ৫০০ টাকা বাকি", Intent.ADD_CREDIT, "করিম")
    assert reply.text == read_back("করিম", CREDIT, Taka(500), Taka(800), Taka(1300))
    assert reply.behaviour is Behaviour.DO
    assert isinstance(reply.session.dialogue, AwaitingYesNo)
    assert reply.session.dialogue.followups_used == 0
    assert (reply.label.intent, reply.label.customer, reply.label.amount) == (
        Intent.ADD_CREDIT, KARIM, Taka(500),
    )  # fmt: skip
    assert reply.why.customer_source == "said"
    assert request.shop.store.load().khata == request.khata  # nothing written


def test_missing_amount_asks_and_keeps_pending() -> None:
    reply, _ = _propose("করিম বাকি নিল", Intent.ADD_CREDIT, "করিম")
    state = _asked(reply)
    assert (reply.behaviour, state.field, state.followups_used) == (
        Behaviour.ASK, AskField.AMOUNT, 1,
    )  # fmt: skip
    assert isinstance(state.pending, PendingEntry)
    assert (state.pending.customer, state.pending.kind) == (KARIM, CREDIT)
    assert reply.label.ask_for is AskField.AMOUNT


def test_same_name_asks_which_with_nicknames() -> None:
    reply, _ = _propose("রহিম ৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "রহিম")
    assert _asked(reply).field is AskField.WHICH_CUSTOMER
    assert reply.text == ask(AskField.WHICH_CUSTOMER, ("বড় রহিম", "ছোট রহিম"))


def test_direction_disagreement_asks_and_labels_no_intent() -> None:
    reply, _ = _propose("করিম ৫০০ টাকা শোধ করল", Intent.ADD_CREDIT, "করিম")
    assert _asked(reply).field is AskField.DIRECTION
    assert reply.label.intent is None
    assert reply.label.amount is None


def test_two_amounts_ask_one_entry_and_go_idle() -> None:
    reply, _ = _propose("করিম ২০০ ৩০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "করিম")
    assert reply.session.dialogue == Idle()
    assert (reply.behaviour, reply.label.ask_for) == (Behaviour.ASK, AskField.ONE_ENTRY)
    assert reply.text == ask(AskField.ONE_ENTRY)


def test_per_unit_asks_total() -> None:
    reply, _ = _propose("করিম ২ কেজি চাল ৬০ টাকা করে বাকি নিল", Intent.ADD_CREDIT, "করিম")
    assert _asked(reply).field is AskField.TOTAL


def test_future_tense_asks_intent() -> None:
    reply, _ = _propose("করিম ৫০০ টাকা শোধ করবে", Intent.ADD_PAYMENT, "করিম")
    assert reply.session.dialogue == Idle()
    assert reply.label.ask_for is AskField.INTENT
    assert reply.label.intent is None


def test_unknown_name_offers_new_customer() -> None:
    reply, _ = _propose("সালাম ৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "সালাম")
    state = _asked(reply)
    assert state.field is AskField.NEW_CUSTOMER
    assert isinstance(state.pending, PendingEntry)
    assert state.pending.new_name == "সালাম"
    assert state.followups_used == 0  # a tap choice costs nothing


def test_near_name_confirms() -> None:
    reply, _ = _propose("করীম ৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "করীম")
    state = _asked(reply)
    assert state.field is AskField.CONFIRM_NAME
    assert state.choices is not None and state.choices.customers[0].id == KARIM


def test_invented_model_name_is_ignored() -> None:
    reply, _ = _propose("৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT, "করিম")
    assert _asked(reply).field is AskField.CUSTOMER


def test_missing_customer_beats_over_cap() -> None:
    reply, _ = _propose("২৫০০০ টাকা বাকি নিল", Intent.ADD_CREDIT)
    assert _asked(reply).field is AskField.CUSTOMER
    assert reply.behaviour is Behaviour.ASK


def test_whole_balance_credit_asks_amount() -> None:
    reply, _ = _propose("করিমের পুরো বাকি লিখো", Intent.ADD_CREDIT, "করিম")
    assert _asked(reply).field is AskField.AMOUNT


def test_voice_read_back_starts_with_did_you_say() -> None:
    text = "করিমের ৫০০ টাকা বাকি"
    request = _request(text, Message(text, "voice", 0.2))
    reply = propose_entry(request, read(text, Intent.ADD_CREDIT), said(Intent.ADD_CREDIT, "করিম"))
    plain = read_back("করিম", CREDIT, Taka(500), Taka(800), Taka(1300))
    assert reply.session.prompt == did_you_say(text, plain)


def _filled(request: Request, amount: int | None) -> PendingEntry:
    return PendingEntry(
        Intent.ADD_CREDIT, KARIM, CREDIT, None if amount is None else Taka(amount),
        origin_of(request, Tier.LLM),
    )  # fmt: skip


def test_continue_after_amount_fill_reads_back() -> None:
    request = _request("করিম বাকি নিল")
    reply = continue_entry(request, _filled(request, 500), 1)
    assert reply.text == read_back("করিম", CREDIT, Taka(500), Taka(800), Taka(1300))
    state = reply.session.dialogue
    assert isinstance(state, AwaitingYesNo) and state.followups_used == 1
    assert isinstance(state.draft.proposal, NewEntry)


def test_second_missing_field_restates() -> None:
    request = _request("করিম বাকি নিল")
    reply = continue_entry(request, _filled(request, None), 1)
    assert (reply.text, reply.session.dialogue) == (RESTATE, Idle())
    expected = ask_reply(request, _filled(request, None), AskFor(AskField.AMOUNT), 1)
    assert reply.label == expected.label


def test_nameless_whole_balance_asks_who_with_the_recent_names() -> None:
    # Never guess whose balance to settle; offer the recent customers.
    reply, _ = _propose("সব বাকি শোধ", Intent.ADD_PAYMENT)
    state = _asked(reply)
    assert state.field is AskField.CUSTOMER
    assert reply.behaviour is Behaviour.ASK
    assert "করিম" in reply.text


def test_the_entry_reading_is_traced_as_direction_and_amount_kind() -> None:
    reply, _ = _propose("করিমের ৫০০ টাকা বাকি", Intent.ADD_CREDIT, "করিম")
    assert (reply.why.direction, reply.why.amount_kind) == ("credit", "one")


def test_an_unclear_direction_is_traced_as_none() -> None:
    reply, _ = _propose("করিম ৫০০", Intent.ADD_CREDIT, "করিম")
    assert reply.why.direction == "none"


PER_UNIT = "করিণ নিল পাঁচ কেজি চাল ষাট টাকা করে"


def _answered(request: Request, amount: int, *fields: AskField) -> PendingEntry:
    return replace(_filled(request, amount), answered=frozenset(fields))


def test_continue_runs_the_sentence_checks_on_the_original_sentence() -> None:
    request = _request(PER_UNIT)
    reply = continue_entry(request, _answered(request, 60, AskField.CONFIRM_NAME), 0)
    assert _asked(reply).field is AskField.TOTAL
    assert reply.text == ask(AskField.TOTAL)


def test_continue_never_asks_an_answered_question_again() -> None:
    request = _request(PER_UNIT)
    pending = _answered(request, 300, AskField.CONFIRM_NAME, AskField.TOTAL)
    reply = continue_entry(request, pending, 0)
    assert reply.text == read_back("করিম", CREDIT, Taka(300), Taka(800), Taka(1100))

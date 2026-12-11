"""Adding a customer by conversation: name from the sentence, category from words, one yes."""

from bakikhata.application.add_customer import continue_customer, propose_customer, start_from_entry
from bakikhata.application.session import Message, Request, origin_of, request_for
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingField, AwaitingYesNo
from bakikhata.domain.conversation.draft import AskField, NewCustomer
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import PendingCustomer, PendingEntry
from bakikhata.domain.conversation.reading import read
from bakikhata.domain.conversation.replies_changes import customer_read_back
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import CREDIT, KARIM, make_shop
from tests.fakes.intent_model import said

REGULAR_SENTENCE = "নতুন খদ্দের জামাল নিয়মিত ক্যাটাগরিতে যোগ করো"
NO_CATEGORY_SENTENCE = "নতুন খদ্দের জামাল যোগ করো"


def _request(text: str) -> Request:
    shop = make_shop()
    return request_for(Message(text), shop, shop.store.load().khata)


def _propose(text: str, customer_text: str):  # type: ignore[no-untyped-def]
    request = _request(text)
    proposal = said(Intent.ADD_CUSTOMER, customer_text)
    return request, propose_customer(request, read(text, proposal.intent), proposal)


def test_named_customer_with_category_reads_back() -> None:
    request, reply = _propose(REGULAR_SENTENCE, "জামাল")
    state = reply.session.dialogue
    assert isinstance(state, AwaitingYesNo)
    proposal = state.draft.proposal
    assert isinstance(proposal, NewCustomer)
    assert (proposal.customer_id, proposal.name.value, proposal.category) == (
        CustomerId("c07"),
        "জামাল",
        Category.REGULAR,
    )
    assert reply.behaviour is Behaviour.DO
    assert reply.text == customer_read_back(
        "জামাল", Category.REGULAR, request.shop.settings.credit_limits.regular
    )
    assert reply.session.prompt == reply.text
    assert reply.label.intent is Intent.ADD_CUSTOMER
    assert reply.label.new_customer_name == "জামাল"


def test_missing_category_asks_without_spending() -> None:
    _, reply = _propose(NO_CATEGORY_SENTENCE, "জামাল")
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert (state.field, state.followups_used) == (AskField.CATEGORY, 0)
    assert reply.behaviour is Behaviour.ASK


def test_existing_name_asks_full_name() -> None:
    _, reply = _propose("নতুন খদ্দের করিম নিয়মিত যোগ করো", "করিম")
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert (state.field, state.followups_used) == (AskField.FULL_NAME, 1)


def test_blocked_request_asks_category() -> None:
    _, reply = _propose("নতুন খদ্দের জামাল ব্লক যোগ করো", "জামাল")
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert state.field is AskField.CATEGORY
    assert isinstance(state.pending, PendingCustomer)
    assert state.pending.category is None


def test_invalid_name_asks_full_name() -> None:
    _, reply = _propose("নতুন খদ্দের রুবেল2 নিয়মিত যোগ করো", "রুবেল2")
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert state.field is AskField.FULL_NAME


def test_invented_name_asks_full_name() -> None:
    _, reply = _propose(REGULAR_SENTENCE, "সালাম")
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert state.field is AskField.FULL_NAME
    assert isinstance(state.pending, PendingCustomer)
    assert state.pending.name_text is None


def test_full_name_then_category_still_reaches_read_back() -> None:
    request = _request("জামাল")
    origin = origin_of(request, Tier.LLM)
    asked = continue_customer(request, PendingCustomer("জামাল", None, origin), 1)
    state = asked.session.dialogue
    assert isinstance(state, AwaitingField)
    assert (state.field, state.followups_used) == (AskField.CATEGORY, 1)
    done = continue_customer(request, PendingCustomer("জামাল", Category.NEW, origin), 1)
    assert isinstance(done.session.dialogue, AwaitingYesNo)
    assert done.behaviour is Behaviour.DO


def test_start_from_entry_keeps_the_sentence_to_resume() -> None:
    request = _request("জামালের ৫০০ টাকা বাকি")
    origin = origin_of(request, Tier.LLM)
    pending = PendingEntry(Intent.ADD_CREDIT, None, CREDIT, Taka(500), origin, new_name="জামাল")
    reply = start_from_entry(request, pending)
    assert reply.session.resume == "জামালের ৫০০ টাকা বাকি"
    assert reply.label.new_customer_name == "জামাল"
    state = reply.session.dialogue
    assert isinstance(state, AwaitingField)
    assert state.field is AskField.CATEGORY
    assert KARIM  # fixture roster is in use

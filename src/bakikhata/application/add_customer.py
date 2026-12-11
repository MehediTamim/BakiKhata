"""Add a customer by conversation: a said name and a category, read back once before the yes.
The name must occur in the sentence; the category is a tap or a word, never blocked here."""

from dataclasses import replace

from bakikhata.application.asking import ask_reply, awaiting_yes
from bakikhata.application.session import Label, Reply, Request, Session, draft_id, origin_of
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.draft import NewCustomer
from bakikhata.domain.conversation.guards.new_customer import CustomerReady, check_new_customer
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.conversation.pending import PendingCustomer, PendingEntry
from bakikhata.domain.conversation.reading import Reading
from bakikhata.domain.conversation.replies_changes import customer_read_back
from bakikhata.domain.customers.category_words import read_category
from bakikhata.domain.customers.roster import next_customer_id
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka


def propose_customer(request: Request, reading: Reading, proposal: IntentProposal) -> Reply:
    name_text = _said_name(proposal.customer_text, reading.text)
    category = _askable(read_category(reading.text))
    pending = PendingCustomer(name_text, category, origin_of(request, proposal.tier))
    return continue_customer(request, pending, 0)


def continue_customer(request: Request, pending: PendingCustomer, used: int) -> Reply:
    max_chars = request.shop.settings.max_customer_name_chars
    checked = check_new_customer(pending.name_text, pending.category, request.book, max_chars)
    if not isinstance(checked, CustomerReady):
        return ask_reply(request, pending, checked, used)
    return _read_back(request, pending, checked, used)


def start_from_entry(request: Request, pending: PendingEntry) -> Reply:
    """After a yes to NEW_CUSTOMER: the entry's sentence is re-run once the customer exists."""
    origin = pending.origin
    customer = PendingCustomer(pending.new_name, _askable(read_category(origin.raw_input)), origin)
    reply = continue_customer(request, customer, 0)
    return replace(reply, session=replace(reply.session, resume=origin.raw_input))


def _read_back(
    request: Request, pending: PendingCustomer, ready: CustomerReady, used: int
) -> Reply:
    proposal = NewCustomer(next_customer_id(request.book), ready.name, ready.category)
    draft = pending.origin.draft(draft_id(request), proposal)
    limit = _limit(request, ready.category)
    text = customer_read_back(ready.name.value, ready.category, limit)
    session: Session = awaiting_yes(request, draft, text, used)
    label = Label(Intent.ADD_CUSTOMER, new_customer_name=pending.name_text)
    return Reply(Behaviour.DO, text, session, label)


def _said_name(customer_text: str, sentence: str) -> str | None:
    name = customer_text.strip()
    return name if name and normalize(name) in sentence else None


def _askable(category: Category | None) -> Category | None:
    return None if category is Category.BLOCKED else category


def _limit(request: Request, category: Category) -> Taka:
    limits = request.shop.settings.credit_limits
    return limits.regular if category is Category.REGULAR else limits.new

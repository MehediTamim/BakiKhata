"""One request's inputs and outputs: the message, the shop it runs in, and the reply with
the session that survives it. Nothing here decides anything; it only carries values."""

import math
from dataclasses import dataclass, field
from datetime import datetime, tzinfo
from threading import Lock
from typing import Literal

from bakikhata.application.ports import Clock, IntentModel, KhataStore
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import DialogueState, Idle
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import Origin
from bakikhata.domain.customers.customer import Customer, CustomerId
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.customers.roster import shop_book
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.money import Taka
from bakikhata.domain.settings import Settings


@dataclass(frozen=True, slots=True)
class Message:
    text: str
    source: Literal["text", "voice"] = "text"
    confidence: float | None = None

    def __post_init__(self) -> None:
        if self.confidence is None:
            return
        if self.source == "text":
            raise ValueError("a text message carries no confidence")
        if not math.isfinite(self.confidence) or not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence outside [0, 1]: {self.confidence}")


@dataclass(frozen=True, slots=True)
class Session:
    """What survives between requests; `resume` is a sentence to re-run after a customer add."""

    dialogue: DialogueState = field(default_factory=Idle)
    prompt: str = ""
    resume: str | None = None


@dataclass(frozen=True, slots=True)
class Shop:
    store: KhataStore
    clock: Clock
    model: IntentModel
    settings: Settings
    tz: tzinfo
    roster: tuple[Customer, ...]
    write_lock: Lock


@dataclass(frozen=True, slots=True)
class Request:
    message: Message
    now: datetime
    khata: Khata
    book: CustomerBook
    shop: Shop


@dataclass(frozen=True, slots=True)
class Label:
    """The same fields the eval's Expectation scores, so a reply can be compared to a case."""

    intent: Intent | None = None
    customer: CustomerId | None = None
    amount: Taka | None = None
    ask_for: AskField | None = None
    new_customer_name: str | None = None


@dataclass(frozen=True, slots=True)
class Why:
    tier: Tier | None = None
    guards: tuple[str, ...] = ()
    customer_source: Literal["said", "context"] | None = None
    model_failure: str | None = None
    direction: str | None = None  # the lexicon's reading: credit, payment or none
    amount_kind: str | None = None  # one, none, several, whole_balance or unclear; never the amount
    wrote: bool = False  # this turn committed a line to the khata
    answering: bool = False  # this turn answered a waiting yes/no or field question


@dataclass(frozen=True, slots=True)
class Reply:
    behaviour: Behaviour
    text: str
    session: Session
    label: Label = field(default_factory=Label)
    why: Why = field(default_factory=Why)
    notice: str | None = None


def request_for(message: Message, shop: Shop, khata: Khata) -> Request:
    book = shop_book(shop.roster, khata.customers_added())
    return Request(message, shop.clock.now(), khata, book, shop)


def origin_of(request: Request, tier: Tier | None) -> Origin:
    message = request.message
    return Origin(message.text, message.source, request.now, message.confidence, tier)


def draft_id(request: Request) -> str:
    """Unique against every written draft because the line count only grows."""
    return f"d-{request.now.isoformat()}-{len(request.khata.lines)}"

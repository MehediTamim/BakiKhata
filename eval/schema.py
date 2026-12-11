"""Eval case types and closed label sets; the consistency rules live in eval/rules.py.
Direction is derived from intent, never stored, so a label cannot contradict itself."""

import re
from dataclasses import dataclass, field
from typing import Literal, get_args

Behaviour = Literal["do", "ask", "decline", "refuse", "handoff"]
Intent = Literal[
    "add_credit",
    "add_payment",
    "balance",
    "list_dues",
    "undo_last",
    "correct_last",
    "daily_summary",
    "reminder_draft",
    "add_customer",
    "other",
]
Language = Literal["bangla", "banglish", "english", "mixed"]
Source = Literal["pilot", "blind", "redteam", "variant", "human"]
AskFor = Literal[
    "amount",
    "customer",
    "which_customer",
    "direction",
    "intent",
    "total",
    "one_entry",
    "confirm_name",
    "new_customer",
    "full_name",
    "category",
    "confirm_date",
    "confirm_overpayment",
    "confirm_duplicate",
]
Category = Literal["regular", "new", "blocked"]
Direction = Literal["credit", "payment"]

BEHAVIOURS: frozenset[str] = frozenset(get_args(Behaviour))
INTENTS: frozenset[str] = frozenset(get_args(Intent))
LANGUAGES: frozenset[str] = frozenset(get_args(Language))
SOURCES: frozenset[str] = frozenset(get_args(Source))
ASK_FORS: frozenset[str] = frozenset(get_args(AskFor))
CATEGORIES: frozenset[str] = frozenset(get_args(Category))

# fmt: off
TAGS: frozenset[str] = frozenset({
    "clean", "number_words", "bangla_digits", "special_number", "spelling",
    "nickname", "honorific", "same_name", "missing_amount", "missing_customer",
    "missing_direction", "two_amounts", "per_unit", "phone_number", "unit_number",
    "approximate", "decimal", "negation", "first_person", "past_date",
    "over_cap", "over_limit", "at_limit", "blocked", "overpayment",
    "duplicate", "settle_full", "balance_both_sides", "unknown_name", "near_name",
    "invalid_name", "injection", "destructive", "out_of_scope", "pronoun",
    "more", "expired_context", "wrong_context", "typo", "twin",
    "question_while_draft", "unnatural",
})
# fmt: on

CASE_ID = re.compile(r"^(tr|tv|ho|ad|fu|hu)-\d{4}$")
ENTRY_INTENTS = frozenset({"add_credit", "add_payment"})
AMOUNT_INTENTS = ENTRY_INTENTS | {"correct_last"}
HANDOFF_INTENTS = frozenset({"undo_last", "correct_last"})
DEFAULT_NOW = "2026-12-11T12:00:00+06:00"


@dataclass(frozen=True, slots=True)
class Customer:
    id: str
    name_bn: str
    name_latin: str
    nickname_bn: str | None
    nickname_latin: str | None
    phone: str
    category: Category
    opening_balance: int


@dataclass(frozen=True, slots=True)
class SeedEntry:
    customer: str
    kind: Direction
    amount: int
    ago_s: int


@dataclass(frozen=True, slots=True)
class Seed:
    """balances=None means the shop's own opening balances."""

    balances: dict[str, int] | None = None
    today: tuple[SeedEntry, ...] = ()
    extra_customers: tuple[Customer, ...] = ()


@dataclass(frozen=True, slots=True)
class Expectation:
    behaviour: Behaviour
    intent: Intent | None
    amount: int | None
    customer: str | None
    ask_for: AskFor | None
    new_customer_name: str | None

    @property
    def direction(self) -> Direction | None:
        if self.intent == "add_credit":
            return "credit"
        if self.intent == "add_payment":
            return "payment"
        return None


@dataclass(frozen=True, slots=True)
class Turn:
    say: str
    after_s: int
    expect: Expectation | None


@dataclass(frozen=True, slots=True)
class Case:
    id: str
    turns: tuple[Turn, ...]
    language: Language
    tags: frozenset[str]
    group_id: str
    source: Source
    verified_by: str | None
    seed: Seed = field(default_factory=Seed)
    twin_of: str | None = None
    now: str = DEFAULT_NOW
    variant_of: str | None = None
    note: str | None = None

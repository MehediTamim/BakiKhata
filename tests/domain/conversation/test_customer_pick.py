"""Tests for picking the customer of a message: the sentence first, then context, then the model."""

from datetime import timedelta
from pathlib import Path

import pytest

from bakikhata.domain.conversation.customer_pick import (
    NewName,
    PickContext,
    Picked,
    last_customer,
    pick_customer,
    recent_customers,
)
from bakikhata.domain.conversation.draft import AskField, NewCustomer, NewEntry
from bakikhata.domain.conversation.guards.result import AskFor
from bakikhata.domain.customers.customer import CustomerId, Name
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.language.follow_up import LastCustomer
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.money import Taka
from bakikhata.infrastructure.storage.roster_file import load_roster
from tests.domain.khata.builders import CREDIT, KARIM, NOON, confirm, put

BOOK = CustomerBook(load_roster(Path(__file__).parents[3] / "eval/cases/shop.json", 30))
FATEMA = CustomerId("c04")
FRESH = LastCustomer(FATEMA, NOON - timedelta(seconds=30))
STALE = LastCustomer(FATEMA, NOON - timedelta(seconds=500))


def _pick(text: str, model: str = "", last: LastCustomer | None = None, offer_new: bool = True):  # type: ignore[no-untyped-def]
    context = PickContext(BOOK, last, NOON, 120)
    return pick_customer(normalize(text), normalize(model), context, offer_new)


def _ids(pick: object) -> tuple[str, ...]:
    assert isinstance(pick, AskFor)
    return tuple(c.id for c in pick.choices)


def test_a_named_customer_is_picked_as_said() -> None:
    assert _pick("করিমের ৫০০ বাকি") == Picked(BOOK.get(KARIM), "said")


def test_two_rahims_ask_which() -> None:
    pick = _pick("রহিম ৫০০ দিল")
    assert isinstance(pick, AskFor) and pick.field is AskField.WHICH_CUSTOMER
    assert _ids(pick) == ("c02", "c03")


def test_a_nickname_picks_one_rahim() -> None:
    assert _pick("ছোট রহিম ২০০ দিল") == Picked(BOOK.get(CustomerId("c03")), "said")


def test_a_named_customer_wins_over_the_pronoun() -> None:
    assert _pick("ওর ২০০ বাকি, করিমের", last=FRESH) == Picked(BOOK.get(KARIM), "said")


def test_a_pronoun_uses_the_last_customer_within_ttl() -> None:
    assert _pick("ওর ২০০ বাকি", last=FRESH) == Picked(BOOK.get(FATEMA), "context")


def test_a_pronoun_after_ttl_asks_for_the_customer() -> None:
    assert _pick("ওর ২০০ বাকি", last=STALE) == AskFor(AskField.CUSTOMER)


def test_a_model_name_not_in_the_sentence_is_ignored() -> None:
    assert _pick("৫০০ বাকি লেখো", model="জামাল") == AskFor(AskField.CUSTOMER)


def test_a_model_name_found_in_the_sentence_is_looked_up() -> None:
    pick = _pick("Karim er 500 baki", model="karim")
    assert pick == Picked(BOOK.get(KARIM), "said")


def test_a_close_model_name_asks_to_confirm() -> None:
    pick = _pick("Karin ke 300 taka baki dao", model="Karin")
    assert isinstance(pick, AskFor) and pick.field is AskField.CONFIRM_NAME
    assert _ids(pick) == ("c01",)


def test_an_unknown_model_name_is_a_new_name() -> None:
    assert _pick("Mostofa ke 300 taka baki dao", model="Mostofa") == NewName("mostofa")


def test_an_unknown_name_asks_when_a_new_customer_is_not_offered() -> None:
    pick = _pick("Mostofa ke 300 taka baki dao", model="Mostofa", offer_new=False)
    assert pick == AskFor(AskField.CUSTOMER)


def test_no_customer_anywhere_asks() -> None:
    assert _pick("৫০০ টাকা বাকি") == AskFor(AskField.CUSTOMER)


def test_last_customer_is_the_last_entry_not_a_customer_line() -> None:
    khata, entry = put(Khata.empty(), NewEntry(KARIM, CREDIT, Taka(500)))
    added = NewCustomer(CustomerId("c20"), Name("সালমা"), Category.NEW)
    khata, _ = khata.record(confirm(added, NOON + timedelta(minutes=1), "d9"), NOON.tzinfo)  # type: ignore[arg-type]
    assert last_customer(khata) == LastCustomer(KARIM, entry.at)


def test_last_customer_of_an_empty_khata_is_none() -> None:
    assert last_customer(Khata.empty()) is None


@pytest.mark.parametrize("model", ["", "  ", "\u200b"])
def test_a_blank_model_name_never_matches(model: str) -> None:
    assert _pick("৫০০ বাকি", model=model) == AskFor(AskField.CUSTOMER)


def test_recent_customers_are_the_last_three_distinct_newest_first() -> None:
    khata = Khata.empty()
    for index, who in enumerate((KARIM, FATEMA, KARIM, CustomerId("c05"), CustomerId("c06"))):
        khata, _ = put(khata, NewEntry(who, CREDIT, Taka(100)), NOON + timedelta(minutes=index))
    assert recent_customers(khata, 3) == (CustomerId("c06"), CustomerId("c05"), KARIM)


def test_recent_customers_of_an_empty_khata_is_empty() -> None:
    assert recent_customers(Khata.empty(), 3) == ()


def test_nameless_whole_balance_asks_who_and_offers_the_recent_names() -> None:
    # Never guess a settle's customer; offer the last 2 or 3.
    context = PickContext(BOOK, FRESH, NOON, 120, recent=(FATEMA, KARIM))
    pick = pick_customer(normalize("সব বাকি শোধ"), "", context, offer_new=True)
    assert isinstance(pick, AskFor) and pick.field is AskField.CUSTOMER
    assert _ids(pick) == ("c04", "c01")

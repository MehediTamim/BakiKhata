"""Tests for CustomerBook matching: exact after normalizing, or a known form; else ask.
Inputs are already normalized text, as the real pipeline feeds them."""

import pytest

from bakikhata.domain.customers.customer import Customer, CustomerId, Name
from bakikhata.domain.customers.customer_book import (
    Ambiguous,
    CustomerBook,
    DuplicateName,
    Found,
    NotFound,
)
from bakikhata.domain.customers.honorifics import strip_honorifics
from bakikhata.domain.khata.policy import Category


def _c(
    cid: str, name: str, spellings: tuple[str, ...] = (), nickname: str | None = None
) -> Customer:
    return Customer(CustomerId(cid), Name(name), spellings, nickname, None, Category.REGULAR)


KARIM = _c("c1", "করিম", ("karim", "korim"))
BORO = _c("c2", "রহিম", ("rahim",), "বড় রহিম")
CHOTO = _c("c3", "রহিম", ("rahim",), "ছোট রহিম")
MINA = _c("c4", "মিনা", ("mina",), "মিনু")


@pytest.fixture
def book() -> CustomerBook:
    return CustomerBook((KARIM, BORO, CHOTO, MINA))


@pytest.mark.parametrize(
    "text",
    ["করিমের কাছে ৫০০", "karimer কাছে", "karim er কাছে", "করিমকে দিলাম", "করিম ভাই ৫০০"],
)
def test_finds_name_with_genitive_suffix(book: CustomerBook, text: str) -> None:
    assert book.scan(text) == Found(KARIM)


def test_finds_latin_spelling_and_known_alternative(book: CustomerBook) -> None:
    assert book.scan("korim ke 500") == Found(KARIM)


def test_place_name_containing_a_customer_name_does_not_match(book: CustomerBook) -> None:
    assert book.scan("করিমগঞ্জ থেকে এসেছে") == NotFound()


def test_bare_rahim_is_ambiguous_between_two(book: CustomerBook) -> None:
    assert book.scan("রহিম ৫০০ টাকা নিল") == Ambiguous((BORO, CHOTO))


def test_nickname_picks_one_rahim(book: CustomerBook) -> None:
    assert book.scan("বড় রহিম ৫০০ টাকা নিল") == Found(BORO)
    assert book.scan("ছোট রহিমকে ২০০") == Found(CHOTO)


def test_nickname_alone_matches(book: CustomerBook) -> None:
    assert book.scan("মিনুর কাছে") == Found(MINA)
    assert book.scan("মিনু ৫০") == Found(MINA)


def test_honorific_is_ignored(book: CustomerBook) -> None:
    assert strip_honorifics("করিম ভাই") == "করিম"
    assert strip_honorifics("karim bhai") == "karim"
    assert book.lookup("করিম ভাই") == Found(KARIM)


def test_two_customers_in_one_text_is_ambiguous(book: CustomerBook) -> None:
    assert book.scan("করিম আর মিনা") == Ambiguous((KARIM, MINA))


def test_same_customer_twice_is_found(book: CustomerBook) -> None:
    assert book.scan("করিম আর karim") == Found(KARIM)


def test_unknown_text_is_not_found(book: CustomerBook) -> None:
    assert book.scan("সালমা ১০০") == NotFound()
    assert CustomerBook(()).scan("করিম") == NotFound()


def test_lookup_uses_llm_text_with_suffix(book: CustomerBook) -> None:
    assert book.lookup("করিমের") == Found(KARIM)
    assert book.lookup("karim er") == Found(KARIM)


def test_lookup_requires_the_whole_text_to_be_a_known_form(book: CustomerBook) -> None:
    assert book.lookup("করিমগঞ্জ") == NotFound()
    assert book.lookup("করিম আর মিনা") == NotFound()
    assert book.lookup("") == NotFound()
    assert book.lookup("রহিম") == Ambiguous((BORO, CHOTO))
    assert book.lookup("বড় রহিমকে") == Found(BORO)


def test_near_match_for_misheard_name(book: CustomerBook) -> None:
    assert book.near("কোরিম") == (KARIM,)
    assert book.near("kariim") == (KARIM,)


def test_no_near_match_for_short_or_distant_names(book: CustomerBook) -> None:
    assert book.near("কম") == ()
    assert book.near("সালমা") == ()
    assert book.near("করিম") == ()  # distance 0 is a match, not a near miss
    assert book.near("কোরিমা") == ()  # distance 2


def test_add_returns_a_new_book_and_keeps_the_old_one(book: CustomerBook) -> None:
    new = _c("c5", "সালমা")
    result = book.add(new)
    assert isinstance(result, CustomerBook)
    assert result.get(CustomerId("c5")) == new
    assert len(book.customers) == 4


def test_add_rejects_duplicate_after_honorifics(book: CustomerBook) -> None:
    result = book.add(_c("c9", "রহিম মিয়া"))
    assert result == DuplicateName(BORO)


def test_add_rejects_duplicate_with_different_case_and_spacing() -> None:
    book = CustomerBook((_c("c1", "Karim Uddin"),))
    assert book.add(_c("c2", "karim  uddin")) == DuplicateName(_c("c1", "Karim Uddin"))


def test_get_returns_customer_and_raises_for_unknown_id(book: CustomerBook) -> None:
    assert book.get(CustomerId("c4")) == MINA
    with pytest.raises(KeyError):
        book.get(CustomerId("nope"))


def test_decomposed_and_precomposed_nukta_forms_match() -> None:
    book = CustomerBook((_c("c1", "রড়িম"),))
    assert book.scan("রড়িম") == Found(_c("c1", "রড়িম"))


def _only(name: str, *spellings: str) -> CustomerBook:
    return CustomerBook((_c("c1", name, spellings),))


@pytest.mark.parametrize(
    ("known", "text"),
    [
        pytest.param("ami", "amir", id="latin-r-on-short-stem"),
        pytest.param("রহি", "রহির", id="bangla-r-on-short-stem"),
        pytest.param("কর", "করে", id="e-suffix-on-short-stem"),
    ],
)
def test_short_stems_never_take_a_one_letter_suffix_in_scan(known: str, text: str) -> None:
    assert _only(known).scan(text) == NotFound()


@pytest.mark.parametrize(
    ("known", "text"),
    [
        pytest.param("ami", "amir", id="amir"),
        pytest.param("ami", "ami r", id="ami-space-r"),
        pytest.param("রহি", "রহির", id="rohir"),
        pytest.param("কর", "করে", id="kore"),
    ],
)
def test_short_stems_never_take_a_one_letter_suffix_in_lookup(known: str, text: str) -> None:
    assert _only(known).lookup(text) == NotFound()


@pytest.mark.parametrize(
    ("known", "text"),
    [
        pytest.param("মিনা", "মিনার", id="bangla-vowel-stem"),
        pytest.param("mina", "minar", id="latin-vowel-stem"),
        pytest.param("mina", "mina r", id="latin-vowel-stem-spaced"),
        pytest.param("করিম", "করিমের", id="multi-letter-suffix-unchanged"),
        pytest.param("করিম", "করিমে", id="e-suffix-on-long-stem"),
    ],
)
def test_allowed_suffixes_still_match(known: str, text: str) -> None:
    customer = _c("c1", known)
    assert CustomerBook((customer,)).lookup(text) == Found(customer)


def test_r_suffix_needs_a_vowel_ending_stem() -> None:
    assert _only("karim").scan("karimr") == NotFound()
    assert _only("করিম").scan("করিমর") == NotFound()


def test_add_raises_on_duplicate_id(book: CustomerBook) -> None:
    with pytest.raises(ValueError, match="c1"):
        book.add(_c("c1", "সালমা"))

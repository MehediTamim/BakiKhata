"""Reading: one normalized sentence with the amount and direction read once."""

from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.reading import read, tokens
from bakikhata.domain.language.amounts import One
from bakikhata.domain.language.direction import Direction
from bakikhata.domain.money import Taka


def test_read_normalizes_once() -> None:
    reading = read("করিম ৫০০ টাকা বাকি নিল", Intent.ADD_CREDIT)
    assert "500" in reading.text
    assert reading.amount == One(Taka(500))
    assert reading.direction.direction is Direction.CREDIT
    assert reading.intent is Intent.ADD_CREDIT


def test_tokens_strip_edge_punctuation() -> None:
    assert tokens("kg, 130 taka। baki.") == ("kg", "130", "taka", "baki")

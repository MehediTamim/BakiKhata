"""Session types: message validation, request building, origin and draft id."""

import pytest

from bakikhata.application.session import Message, Reply, Session, draft_id, origin_of, request_for
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import Idle
from bakikhata.domain.khata.entry import Tier
from tests.application.shop_fixtures import CREDIT, KARIM, NOON, make_shop, seeded


@pytest.mark.parametrize("confidence", [-0.1, 1.1, float("nan"), float("inf")])
def test_message_refuses_bad_confidence(confidence: float) -> None:
    with pytest.raises(ValueError, match="confidence"):
        Message("x", "voice", confidence)


def test_message_accepts_none_and_unit_range() -> None:
    assert Message("x", "voice", None).confidence is None
    assert Message("x", "voice", 0.0).confidence == 0.0
    assert Message("x", "voice", 1.0).confidence == 1.0


def test_text_message_carries_no_confidence() -> None:
    with pytest.raises(ValueError, match="text"):
        Message("x", "text", 0.9)


def test_new_session_is_idle_with_no_prompt() -> None:
    session = Session()
    assert session.dialogue == Idle()
    assert (session.prompt, session.resume) == ("", None)


def test_reply_defaults_are_empty_label_and_why() -> None:
    reply = Reply(Behaviour.ASK, "x", Session())
    assert reply.label.intent is None
    assert reply.why.guards == ()
    assert reply.notice is None


def test_request_for_stamps_now_and_builds_the_book() -> None:
    shop = make_shop()
    request = request_for(Message("করিমের ৫০০ বাকি"), shop, shop.store.load().khata)
    assert request.now == NOON
    assert len(request.book.customers) == 6


def test_origin_carries_the_message_and_tier() -> None:
    shop = make_shop()
    request = request_for(Message("x", "voice", 0.8), shop, shop.store.load().khata)
    origin = origin_of(request, Tier.RULES)
    assert (origin.raw_input, origin.source, origin.confidence, origin.tier) == (
        "x", "voice", 0.8, Tier.RULES,
    )  # fmt: skip
    assert origin.created_at == NOON


def test_draft_id_is_unique_per_line_count() -> None:
    shop = make_shop()
    first = request_for(Message("x"), shop, shop.store.load().khata)
    seeded(shop.store, (KARIM, CREDIT, 100, NOON))
    second = request_for(Message("x"), shop, shop.store.load().khata)
    assert draft_id(first) == f"d-{NOON.isoformat()}-0"
    assert draft_id(second) == f"d-{NOON.isoformat()}-1"

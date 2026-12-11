"""Reply fields for traces: labels, why and waiting state, never any said or replied text."""

from datetime import datetime, timedelta, timezone
from typing import get_args

import pytest

from bakikhata.application.reply_trace import BUDGET_NAMES, label_fields, reply_fields
from bakikhata.application.session import Label, Reply, Session, Why
from bakikhata.application.understand import Reason
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue_states import AwaitingField, AwaitingYesNo
from bakikhata.domain.conversation.draft import AskField, Draft, NewEntry
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.conversation.pending import Origin, PendingEntry
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import EntryKind, Tier
from bakikhata.domain.money import Taka

NOON = datetime(2026, 12, 11, 12, tzinfo=timezone(timedelta(hours=6)))
CREDIT_LABEL = Label(Intent.ADD_CREDIT, CustomerId("c01"), Taka(500))


def test_label_fields_use_eval_strings() -> None:
    assert label_fields(Behaviour.DO, CREDIT_LABEL) == {
        "behaviour": "do",
        "intent": "add_credit",
        "amount": 500,
        "customer": "c01",
        "ask_for": None,
        "new_customer_name": None,
    }
    prefixed = label_fields(Behaviour.ASK, Label(ask_for=AskField.AMOUNT), "r1.")
    assert set(prefixed) == {
        f"r1.{key}"
        for key in ("behaviour", "intent", "amount", "customer", "ask_for", "new_customer_name")
    }
    assert prefixed["r1.ask_for"] == "amount"


PENDING = PendingEntry(
    Intent.ADD_CREDIT, None, None, None, Origin("raw sentence", "text", NOON, None, Tier.LLM)
)


def _reply(session: Session, why: Why) -> Reply:
    return Reply(Behaviour.ASK, "reply text", session, Label(ask_for=AskField.AMOUNT), why)


def test_reply_fields_carry_why_and_waiting_state() -> None:
    waiting = Session(AwaitingField(PENDING, AskField.AMOUNT, NOON, 0))
    fields = reply_fields(_reply(waiting, Why(Tier.LLM, ("ask:amount",), "said", None)))
    assert fields["tier"] == "llm"
    assert fields["guards"] == "ask:amount"
    assert fields["customer_source"] == "said"
    assert fields["awaiting"] == "field"
    assert fields["notice"] is False
    assert fields["ask_for"] == "amount"


def test_reply_fields_idle_and_yes_no() -> None:
    fields = reply_fields(_reply(Session(), Why()))
    assert fields["awaiting"] is None
    assert fields["tier"] is None
    assert fields["guards"] == ""
    draft = Draft("d1", NewEntry(CustomerId("c01"), EntryKind.CREDIT, Taka(5)), "x", "text", NOON)
    yes_no = reply_fields(_reply(Session(AwaitingYesNo(draft, NOON, 0)), Why()))
    assert yes_no["awaiting"] == "yes_no"


@pytest.mark.parametrize("reason", get_args(Reason))
def test_budget_names(reason: str) -> None:
    fields = reply_fields(_reply(Session(), Why(model_failure=reason)))
    named = {
        "timeout": "llm_timeout",
        "wall": "wall",
        "llm_calls": "llm_calls",
        "retries": "retries",
    }
    assert fields["budget_exceeded"] == named.get(reason)
    assert fields["model_failure"] == reason
    assert set(BUDGET_NAMES) == {"llm_calls", "retries", "wall", "timeout"}


def test_notice_is_a_flag_not_text() -> None:
    reply = Reply(Behaviour.DO, "reply text", Session(), notice="duplicate warning")
    assert reply_fields(reply)["notice"] is True


def test_no_text_in_fields() -> None:
    reply = Reply(Behaviour.DO, "reply text", Session(), notice="notice text")
    values = [str(v) for v in reply_fields(reply).values()]
    assert not any("reply text" in v or "notice text" in v for v in values)


def test_reply_fields_carry_the_decision_facts() -> None:
    why = Why(Tier.RULES, (), "said", None, direction="credit", amount_kind="one", wrote=True)
    fields = reply_fields(Reply(Behaviour.DO, "t", Session(), CREDIT_LABEL, why))
    assert (fields["direction"], fields["amount_kind"], fields["wrote"]) == ("credit", "one", True)
    assert fields["answering"] is False

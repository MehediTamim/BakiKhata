"""The probe: one model outcome per sentence, and the labels runs 1 to 4 and the policies give."""

from datetime import datetime, timedelta, timezone

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut
from bakikhata.domain.conversation.customer_pick import PickContext
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.customers.customer_book import CustomerBook
from bakikhata.interface.ablation.probe import model_outcome, probe_fields
from tests.fakes.intent_model import FakeIntentModel, said

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone(timedelta(hours=6)))
TEXT = "করিম ৫০০ টাকা বাকি নিল"


def test_valid_first_reply() -> None:
    proposal = said(Intent.ADD_CREDIT, "করিম", "৫০০")
    assert model_outcome(FakeIntentModel(proposal), TEXT) == (proposal, "valid_first")


def test_retry_after_an_invalid_first_reply() -> None:
    proposal = said(Intent.ADD_CREDIT, "করিম", "৫০০")
    model = FakeIntentModel(ModelReplyInvalid("x"), proposal)
    assert model_outcome(model, TEXT) == (proposal, "valid_retry")


def test_two_invalid_replies_and_a_timeout() -> None:
    twice = FakeIntentModel(ModelReplyInvalid("x"), ModelReplyInvalid("y"))
    assert model_outcome(twice, TEXT) == ("invalid", "invalid")
    assert model_outcome(FakeIntentModel(ModelTimedOut("t")), TEXT) == ("timeout", "timeout")


def test_fields_hold_runs_one_to_four_and_the_policies(book: CustomerBook) -> None:
    proposal = said(Intent.ADD_CREDIT, "করিম", "৫০০")
    fields = probe_fields(proposal, TEXT, PickContext(book, None, NOW, 120))
    assert fields["r1.behaviour"] == "do"
    assert fields["r1.customer"] == "c01"
    assert fields["r2.amount"] == 500
    assert fields["dir.llm_only"] == "credit"
    assert fields["dir.agree_or_ask"] == "credit"
    assert len(fields) == 4 * 6 + 4


def test_failed_model_asks_intent_in_every_run(book: CustomerBook) -> None:
    fields = probe_fields("invalid", TEXT, PickContext(book, None, NOW, 120))
    assert [fields[f"r{n}.ask_for"] for n in range(1, 5)] == ["intent"] * 4
    assert fields["dir.llm_only"] is None
    assert fields["dir.lexicon_only"] == "credit"

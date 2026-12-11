import pytest
from pydantic import ValidationError

from bakikhata.interface.api.schemas import MessageIn, ReplyOut, WhyOut


def test_message_in_forbids_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        MessageIn.model_validate({"text": "x", "amount": 5})


def test_reply_out_dumps_the_page_contract() -> None:
    why = WhyOut(tier="rules", guards=[], customer_source=None, model_failure=None, elapsed_ms=3)
    reply = ReplyOut(behaviour="do", text="t", choices=["হ্যাঁ"], turn="abc", why=why)
    dumped = reply.model_dump()
    assert list(dumped) == ["behaviour", "text", "choices", "turn", "heard", "notice", "why"]
    assert list(dumped["why"]) == [
        "tier",
        "guards",
        "customer_source",
        "model_failure",
        "elapsed_ms",
    ]

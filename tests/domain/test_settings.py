import dataclasses
from operator import attrgetter

import pytest

from bakikhata.domain.money import Taka
from bakikhata.domain.settings import Settings


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("amount_cap", Taka(20_000)),
        ("duplicate_window_s", 60),
        ("llm_timeout_s", 8.0),
        ("asr_min_confidence", None),
        ("max_audio_s", 10),
        ("max_audio_bytes", 2_000_000),
        ("max_text_chars", 300),
        ("max_customer_name_chars", 30),
        ("context_ttl_s", 120),
        ("draft_ttl_s", 120),
        ("timezone", "Asia/Dhaka"),
        ("credit_limits.regular", Taka(5_000)),
        ("credit_limits.new", Taka(1_000)),
        ("credit_limits.blocked", Taka(0)),
        ("budget.max_llm_calls", 1),
        ("budget.max_retries", 1),
        ("budget.max_followups", 1),
        ("budget.max_wall_s_text", 10.0),
        ("budget.max_wall_s_voice", 20.0),
        ("budget.max_tokens_per_call", 256),
        ("breaker.failures", 3),
        ("breaker.cooldown_s", 60.0),
        ("rate_limit.capacity", 10),
        ("rate_limit.refill_per_s", 1.0),
    ],
    ids=lambda v: v if isinstance(v, str) else None,
)
def test_default_matches_the_design(path: str, expected: object) -> None:
    assert attrgetter(path)(Settings()) == expected


def test_is_immutable() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        Settings().max_text_chars = 10  # type: ignore[misc]


def test_override_makes_a_new_object() -> None:
    base = Settings()
    tighter = dataclasses.replace(base, amount_cap=Taka(5_000))
    assert (tighter.amount_cap, base.amount_cap) == (Taka(5_000), Taka(20_000))


def test_router_defaults_keep_the_shortcut_off() -> None:
    router = Settings().router
    assert router.shortcut_min_top1 is None
    assert router.shortcut_min_margin == 0.0
    assert router.neighbours == 20

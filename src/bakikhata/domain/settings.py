"""Every tunable number of the shop in one frozen object, with the design's defaults.
Pure data: no env reads here; composition.py is the only place that may override values."""

from dataclasses import dataclass, field

from bakikhata.domain.money import Taka


@dataclass(frozen=True, slots=True)
class CreditLimits:
    regular: Taka = Taka(5_000)
    new: Taka = Taka(1_000)
    blocked: Taka = Taka(0)  # displayed only; policy refuses all credit for blocked


@dataclass(frozen=True, slots=True)
class BudgetLimits:
    max_llm_calls: int = 1
    max_retries: int = 1
    max_followups: int = 1
    max_wall_s_text: float = 10.0
    max_wall_s_voice: float = 20.0
    max_tokens_per_call: int = 256


@dataclass(frozen=True, slots=True)
class BreakerSettings:
    failures: int = 3
    cooldown_s: float = 60.0


@dataclass(frozen=True, slots=True)
class RateLimitSettings:
    capacity: int = 10  # a burst of taps and messages
    refill_per_s: float = 1.0


@dataclass(frozen=True, slots=True)
class RouterSettings:
    shortcut_min_top1: float | None = None  # None: shortcut off until decision 67's gate passes
    shortcut_min_margin: float = 0.0
    neighbours: int = 20  # examples read for the shortcut's class margin


@dataclass(frozen=True, slots=True)
class Settings:
    amount_cap: Taka = Taka(20_000)
    duplicate_window_s: int = 60
    llm_timeout_s: float = 8.0
    # None until plan 08 measures real clips; a guessed threshold would be a fake number.
    asr_min_confidence: float | None = None
    max_audio_s: int = 10
    max_audio_bytes: int = 2_000_000
    max_text_chars: int = 300
    max_customer_name_chars: int = 30
    context_ttl_s: int = 120
    draft_ttl_s: int = 120
    timezone: str = "Asia/Dhaka"
    credit_limits: CreditLimits = field(default_factory=CreditLimits)
    budget: BudgetLimits = field(default_factory=BudgetLimits)
    breaker: BreakerSettings = field(default_factory=BreakerSettings)
    rate_limit: RateLimitSettings = field(default_factory=RateLimitSettings)
    router: RouterSettings = field(default_factory=RouterSettings)

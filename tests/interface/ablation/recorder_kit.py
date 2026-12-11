"""Helpers for the recorder tests: a tiny cases folder, a bench over a chat, trace reading."""

import json
from datetime import datetime
from pathlib import Path

from eval.load import load_shop, to_line
from eval.schema import DEFAULT_NOW, Case, Expectation, Seed, Turn

from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.ollama.client import Chat
from bakikhata.infrastructure.ollama.intent_model import OllamaIntentModel
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT, load_prompt
from bakikhata.infrastructure.ollama.response_cache import CachedChat, ResponseCache
from bakikhata.infrastructure.tracing.jsonl_tracer import JsonlTracer
from bakikhata.interface.ablation.recorder import Bench
from tests.fakes.clock import FixedClock

CLOCK = FixedClock(datetime.fromisoformat(DEFAULT_NOW))
SHOP_FILE = Path("eval/cases/shop.json")
SAY = "করিমের ৫০০ টাকা বাকি লেখো"
CREDIT = '{"intent": "add_credit", "customer_text": "করিমের", "amount_text": "৫০০"}'


def gold(intent: str, amount: int | None, customer: str | None) -> Expectation:
    return Expectation("do", intent, amount, customer, None, None)  # type: ignore[arg-type]


def make_case(case_id: str, turns: list[Turn], seed: Seed | None = None) -> Case:
    return Case(
        case_id, tuple(turns), "bangla", frozenset({"clean"}), "g1", "blind", None,
        seed or Seed(), now=DEFAULT_NOW,
    )  # fmt: skip


def credit_case(case_id: str = "ho-0001", amount: int = 500, seed: Seed | None = None) -> Case:
    return make_case(case_id, [Turn(SAY, 0, gold("add_credit", amount, "c01"))], seed)


def write_cases(root: Path, split: str, cases: list[Case]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "shop.json").write_text(SHOP_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    lines = [to_line(c) for c in cases]
    (root / f"{split}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root


def bench(tmp_path: Path, chat: Chat | None, prompt: Path = DEFAULT_PROMPT, tag: str = "") -> Bench:
    tracer = JsonlTracer(tmp_path / f"traces{tag}.jsonl", CLOCK)
    cache = CachedChat(ResponseCache(tmp_path / "cache.jsonl", "m", "d"), chat)
    model = OllamaIntentModel(cache, load_prompt(prompt), OllamaOptions(), tracer)
    work = tmp_path / f"work{tag}"
    work.mkdir(exist_ok=True)
    return Bench(model, tracer, Settings(), load_shop(SHOP_FILE), work)


def records(tmp_path: Path, tag: str = "") -> list[dict[str, object]]:
    path = tmp_path / f"traces{tag}.jsonl"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def fields(record: dict[str, object]) -> dict[str, object]:
    value = record["fields"]
    assert isinstance(value, dict)
    return value

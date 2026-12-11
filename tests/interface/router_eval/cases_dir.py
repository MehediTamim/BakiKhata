"""Test helpers for the router probe: a tiny cases folder and a model over a SentenceChat."""

import json
from datetime import UTC, datetime
from pathlib import Path

from bakikhata.application.ports import Tracer
from bakikhata.infrastructure.ollama.client import Chat
from bakikhata.infrastructure.ollama.intent_model import OllamaIntentModel
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT, load_prompt
from tests.fakes.clock import FixedClock

CLOCK = FixedClock(datetime(2026, 12, 11, 12, 0, tzinfo=UTC))
PREFIX = {"train": "tr", "heldout": "ho", "adversarial": "ad"}
SHOP = Path(__file__).parents[3] / "eval" / "cases" / "shop.json"
VALID = '{"intent": "add_credit", "customer_text": "করিম", "amount_text": "500"}'
EXPECT = {"behaviour": "do", "intent": "add_credit", "amount": 500, "customer": "c01",
          "ask_for": None, "new_customer_name": None}  # fmt: skip


def _case(case_id: str, says: list[str]) -> str:
    base = {"id": case_id, "language": "bangla", "tags": ["clean"], "group_id": "g1",
            "source": "blind", "verified_by": None}  # fmt: skip
    if len(says) == 1:
        return json.dumps(base | {"say": says[0], "expect": EXPECT}, ensure_ascii=False)
    turns = [{"say": s, "after_s": 0, "expect": EXPECT} for s in says]
    return json.dumps(base | {"turns": turns}, ensure_ascii=False)


def make_cases(root: Path, split: str, cases: list[list[str]]) -> Path:
    """One case per inner list of sentences, ids `ho-0001` onward (tr, ad by split)."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "shop.json").write_text(SHOP.read_text(encoding="utf-8"), encoding="utf-8")
    lines = [_case(f"{PREFIX[split]}-{n:04d}", says) for n, says in enumerate(cases, start=1)]
    (root / f"{split}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root


def intent_model(chat: Chat, tracer: Tracer, prompt: Path = DEFAULT_PROMPT) -> OllamaIntentModel:
    return OllamaIntentModel(chat, load_prompt(prompt), OllamaOptions(), tracer)

"""Trace-line and case-file builders for the ablation scorer tests (synthetic data only)."""

import json
from typing import Any

LABEL = {
    "behaviour": "do",
    "intent": "add_credit",
    "amount": 500,
    "customer": "c01",
    "ask_for": None,
    "new_customer_name": None,
}


def record(kind: str, at: tuple[str, str, int], fields: dict[str, object]) -> str:
    base = {"case_id": at[0], "split": at[1], "turn": at[2]}
    spans = [
        {
            "name": "llm.intent",
            "ms": 2.0,
            "fields": {
                "model_ms": 900,
                "outcome": "valid",
                "prompt_tokens": 400,
                "output_tokens": 40,
            },
        }
    ]
    return json.dumps(
        {
            "trace_id": "t",
            "kind": kind,
            "started_at": "2026-12-11T12:00:00+06:00",
            "total_ms": 20.0,
            "fields": base | fields,
            "spans": spans,
        }
    )


def probe(case: str, split: str, turn: int, r1_intent: str = "add_credit") -> str:
    fields: dict[str, object] = {"llm_outcome": "valid_first"}
    for run in ("r1", "r2", "r3", "r4"):
        fields |= {f"{run}.{k}": v for k, v in LABEL.items()}
    fields["r1.intent"] = r1_intent
    fields |= {
        "dir.llm_only": "credit",
        "dir.lexicon_only": "credit",
        "dir.agree_or_ask": "credit",
        "dir.lexicon_else_llm": None,
    }
    return record("eval_probe", (case, split, turn), fields)


def turn(case: str, split: str, turn: int, kind: str = "eval_turn", **patch: Any) -> str:
    fields = LABEL | {
        "tier": "llm",
        "guards": "",
        "customer_source": "said",
        "model_failure": None,
        "budget_exceeded": None,
        "awaiting": "yes_no",
        "notice": False,
        "lines_written": 0,
        "was_awaiting": None,
        "said_yes": False,
    }
    if kind == "eval_answer":
        fields |= {
            "answer": "yes",
            "answer_no": 1,
            "lines_written": 1,
            "was_awaiting": "yes_no",
            "said_yes": True,
        }
    return record(kind, (case, split, turn), fields | patch)


def single_lines(verified: str | None, say: str) -> str:
    rows = [
        {
            "id": f"ho-000{i}",
            "say": say,
            "language": "bangla",
            "tags": ["clean"],
            "group_id": f"g{i}",
            "source": "blind",
            "verified_by": verified,
            "expect": LABEL,
        }
        for i in (1, 2, 3)
    ]
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"


def followup(verified: str | None) -> str:
    turns = [
        {"say": "অন্য কথা", "after_s": 0, "expect": None},
        {"say": "হ্যাঁ", "after_s": 5, "expect": LABEL},
    ]
    row = {
        "id": "fu-0001",
        "turns": turns,
        "language": "bangla",
        "tags": ["pronoun"],
        "group_id": "gf",
        "source": "human",
        "verified_by": verified,
    }
    return json.dumps(row, ensure_ascii=False) + "\n"

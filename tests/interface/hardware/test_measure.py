"""measure() with an injected clock and fakes; no model, no /proc of another process."""

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from bakikhata.interface.hardware.__main__ import facts_json, load_sentences
from bakikhata.interface.hardware.measure import (
    HardwareBusy,
    HardwareFacts,
    exclusive_lock,
    measure,
)


class StepClock:
    """Each now() call is 0.1 s after the previous one."""

    def __init__(self) -> None:
        self.calls = 0

    def now(self) -> datetime:
        self.calls += 1
        return datetime(2026, 1, 1, tzinfo=UTC) + timedelta(milliseconds=100 * self.calls)


def test_measure_uses_injected_clock() -> None:
    facts = measure([lambda: None] * 30, lambda: None, StepClock(), os.getpid())
    assert facts.cold_start_s == pytest.approx(0.1)
    assert len(facts.warm_ms) == 30
    assert all(ms == pytest.approx(100.0) for ms in facts.warm_ms)
    assert facts.sentences == 30
    assert facts.peak_rss_mb > 0


def test_warm_ms_excludes_the_boot_call() -> None:
    order: list[str] = []
    measure(
        [lambda: order.append("ask")] * 2, lambda: order.append("boot"), StepClock(), os.getpid()
    )
    assert order == ["boot", "ask", "ask"]


def test_two_models_never_loaded_together(tmp_path: Path) -> None:
    lock = tmp_path / "model.lock"
    with exclusive_lock(lock), pytest.raises(HardwareBusy), exclusive_lock(lock):
        pass
    with exclusive_lock(lock):  # released after the first holder left
        pass


def test_load_sentences_takes_distinct_single_turn_says(tmp_path: Path) -> None:

    train = tmp_path / "train.jsonl"
    rows = [{"say": "a"}, {"turns": []}, {"say": "a"}, {"say": "b"}, {"say": "c"}]
    train.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    assert load_sentences(train, 2) == ["a", "b"]
    with pytest.raises(ValueError, match="fewer than 5"):
        load_sentences(train, 5)


def test_facts_json_is_sorted_and_carries_threads() -> None:
    text = facts_json(HardwareFacts(5000.0, 12.5, (100.0, 200.0), 2), 6)
    assert json.loads(text) == {
        "cold_start_s": 12.5, "peak_rss_mb": 5000.0, "sentences": 2, "threads": 6,
        "warm_ms": [100.0, 200.0],
    }  # fmt: skip
    assert text.endswith("}\n")

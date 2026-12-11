"""The ablation command in replay mode: a stable run.json, and a clean stop on a cache miss."""

import json
from pathlib import Path

import pytest
from eval.schema import Case

from bakikhata.domain.language.normalize import normalize
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT
from bakikhata.interface.ablation.__main__ import main
from bakikhata.interface.ablation.recorder import record_splits
from tests.infrastructure.ollama.sentence_chat import SentenceChat
from tests.interface.ablation.recorder_kit import (
    CREDIT,
    SAY,
    bench,
    credit_case,
    write_cases,
)


@pytest.fixture
def recorded(tmp_path: Path) -> Path:
    """A cases folder and a cache recorded over it (as the cache file the command reads)."""
    cases: list[Case] = [credit_case(), credit_case("ho-0002")]
    root = write_cases(tmp_path / "cases", "heldout", cases)
    chat = SentenceChat({normalize(SAY): CREDIT})
    record_splits(root, ["heldout"], None, bench(tmp_path, chat))
    return tmp_path


def _args(tmp_path: Path, out: str, prompt: Path = DEFAULT_PROMPT) -> list[str]:
    cache, target, cases = tmp_path / "cache.jsonl", tmp_path / out, tmp_path / "cases"
    return ["replay", "--cache", str(cache), "--out", str(target), "--cases", str(cases),
            "--splits", "heldout", "--prompt", str(prompt)]  # fmt: skip


def test_run_file_is_stable(recorded: Path) -> None:
    assert main(_args(recorded, "one")) == 0
    assert main(_args(recorded, "two")) == 0
    first = (recorded / "one" / "run.json").read_bytes()
    assert first == (recorded / "two" / "run.json").read_bytes()
    run = json.loads(first)
    assert run["cases"] == {"heldout": 2}
    assert run["model"] == "m"
    assert run["options"] == OllamaOptions().model_options()
    assert len(run["prompt_sha256"]) == 64


def test_replay_miss_stops_the_run(recorded: Path, capsys: pytest.CaptureFixture[str]) -> None:
    edited = recorded / "intent.md"
    edited.write_text(
        DEFAULT_PROMPT.read_text(encoding="utf-8").replace("## system\n", "## system\nextra "),
        encoding="utf-8",
    )
    assert main(_args(recorded, "out", edited)) == 2
    assert "ho-0001" in capsys.readouterr().err


def test_a_bad_cache_header_stops_the_run(
    recorded: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (recorded / "cache.jsonl").write_text("{}\n", encoding="utf-8")
    assert main(_args(recorded, "out")) == 2
    assert "header" in capsys.readouterr().err


def test_replay_clears_old_traces(recorded: Path) -> None:
    out = recorded / "out"
    out.mkdir()
    (out / "traces.jsonl").write_text("stale\n", encoding="utf-8")
    assert main(_args(recorded, "out")) == 0
    assert "stale" not in (out / "traces.jsonl").read_text(encoding="utf-8")

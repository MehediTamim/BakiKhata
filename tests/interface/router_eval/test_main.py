"""The router probe command: rules, record and replay modes, stops and the run file.
Record goes through an injected chat; replay must never need one."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bakikhata.infrastructure.ollama.client import Chat
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT, IntentPrompt
from bakikhata.infrastructure.tracing.jsonl_tracer import JsonlTracer
from bakikhata.interface.router_eval import run_file
from bakikhata.interface.router_eval.__main__ import main
from tests.infrastructure.ollama.sentence_chat import SentenceChat
from tests.interface.router_eval.cases_dir import VALID, make_cases
from tests.interface.router_eval.test_probe import OPEN, RULED

DIGEST = "sha256:test"
SAYS = [[RULED], [OPEN]]
DROPPED = {"trace_id", "started_at", "total_ms"}


def connect_to(chat: Chat):  # type: ignore[no-untyped-def]
    def connect(_: OllamaOptions, __: IntentPrompt, ___: JsonlTracer) -> tuple[Chat, str]:
        return chat, DIGEST

    return connect


def lines(path: Path) -> list[dict[str, object]]:
    found = [json.loads(text) for text in path.read_text(encoding="utf-8").splitlines()]
    for record in found:
        for key in DROPPED:
            record.pop(key)
        for span in record["spans"]:
            span.pop("ms")
            span["fields"].pop("cached", None)  # false when recorded, true when replayed
    return found


def record(tmp_path: Path, name: str = "rec") -> Path:
    cases = make_cases(tmp_path / "cases", "heldout", SAYS)
    answers = SentenceChat({RULED: VALID, OPEN: VALID})
    argv = [
        "record",
        "--splits",
        "heldout",
        "--cases",
        str(cases),
        "--cache",
        str(tmp_path / "c.jsonl"),
    ]
    assert main([*argv, "--out", str(tmp_path / name)], connect_to(answers)) == 0
    return cases


def replay(tmp_path: Path, name: str, *extra: str) -> int:
    argv = [
        "replay",
        "--splits",
        "heldout",
        "--cases",
        str(tmp_path / "cases"),
        "--cache",
        str(tmp_path / "c.jsonl"),
    ]
    return main([*argv, "--out", str(tmp_path / name), *extra])


def test_rules_mode_needs_no_model(tmp_path: Path) -> None:
    cases = make_cases(tmp_path / "cases", "train", SAYS)
    out = tmp_path / "out"
    assert main(["rules", "--splits", "train", "--cases", str(cases), "--out", str(out)]) == 0
    found = lines(out / "traces.jsonl")
    assert [r["fields"]["llm.outcome"] for r in found] == ["skipped", "skipped"]  # type: ignore[index]
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert (run["tiers"], run["digest"], run["model"]) == (["rules"], None, None)


def test_record_then_replay_gives_equal_traces(tmp_path: Path) -> None:
    record(tmp_path)
    assert replay(tmp_path, "rep") == 0
    assert lines(tmp_path / "rec" / "traces.jsonl") == lines(tmp_path / "rep" / "traces.jsonl")
    assert (tmp_path / "rec" / "traces-warm-up.jsonl").exists() is False  # fake connect skips it


def test_replay_miss_stops_with_the_case_id(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    record(tmp_path)
    changed = tmp_path / "prompt.md"
    text = DEFAULT_PROMPT.read_text(encoding="utf-8")
    changed.write_text(text.replace("## system\n", "## system\nextra ", 1), encoding="utf-8")
    assert replay(tmp_path, "rep", "--prompt", str(changed)) == 2
    assert "ho-0001" in capsys.readouterr().err


def test_run_file_is_stable_and_names_the_rules(tmp_path: Path) -> None:
    record(tmp_path)
    assert replay(tmp_path, "a") == 0
    assert replay(tmp_path, "b") == 0
    first = (tmp_path / "a" / "run.json").read_bytes()
    assert first == (tmp_path / "b" / "run.json").read_bytes()
    run = json.loads(first)
    assert run["rules_sha256"] == run_file.rules_sha256()
    assert (run["cases"], run["digest"], run["tiers"]) == ({"heldout": 2}, DIGEST, ["rules", "llm"])


def test_module_runs_main_when_executed() -> None:
    # `python -m` must reach main(); unit tests call main() directly and would miss a missing guard
    done = subprocess.run(
        [sys.executable, "-m", "bakikhata.interface.router_eval", "--help"],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode == 0
    assert "usage" in done.stdout

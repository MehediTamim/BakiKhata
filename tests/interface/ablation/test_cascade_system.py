"""Run 6: the recorder with the cascade as the system, probes off, and the command's flags."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from eval.schema import Case, Turn

from bakikhata.application.intent.cascade import Cascade
from bakikhata.domain.language.normalize import normalize
from bakikhata.interface.ablation.__main__ import cache_lines, main
from bakikhata.interface.ablation.recorder import Bench, record_case, record_splits
from bakikhata.interface.router_eval.run_file import rules_sha256
from tests.infrastructure.ollama.sentence_chat import SentenceChat
from tests.interface.ablation.recorder_kit import (
    CREDIT,
    SAY,
    bench,
    credit_case,
    fields,
    gold,
    make_case,
    records,
    write_cases,
)

RULES_SAY = "করিম ভাই ৫০০ টাকার বাকি নিল"
ABSTAINS = "করিম পাঁচশো টাকা বাকি নিল"


def _case(say: str, case_id: str = "ho-0001") -> Case:
    return make_case(case_id, [Turn(say, 0, gold("add_credit", 500, "c01"))])


def _cascade(tmp_path: Path, chat: SentenceChat, tag: str = "") -> Bench:
    base = bench(tmp_path, chat, tag=tag)
    return replace(base, system=Cascade(base.model, base.tracer), probe=False)


def _turn_fields(tmp_path: Path, tag: str = "") -> dict[str, object]:
    turns = [r for r in records(tmp_path, tag) if r["kind"] == "eval_turn"]
    return fields(turns[0])


def test_cascade_system_answers_rules_turns_without_chat(tmp_path: Path) -> None:
    chat = SentenceChat({})
    record_case(_case(RULES_SAY), "heldout", _cascade(tmp_path, chat))
    assert chat.calls == 0
    assert _turn_fields(tmp_path)["tier"] == "rules"


def test_abstaining_sentence_reaches_the_llm_through_the_cache(tmp_path: Path) -> None:
    key = normalize(ABSTAINS)
    first = SentenceChat({key: CREDIT})
    record_case(_case(ABSTAINS), "heldout", _cascade(tmp_path, first, "a"))
    assert first.calls == 1
    assert _turn_fields(tmp_path, "a")["tier"] == "llm"
    replay = SentenceChat({})
    record_case(_case(ABSTAINS), "heldout", _cascade(tmp_path, replay, "b"))
    assert replay.calls == 0
    assert _content(tmp_path, "a") == _content(tmp_path, "b")


def _content(tmp_path: Path, tag: str) -> list[object]:
    """Rows without time fields, so a record and its replay compare equal."""
    return [(r["kind"], fields(r)) for r in records(tmp_path, tag)]


def test_no_probe_writes_only_turn_and_answer_rows(tmp_path: Path) -> None:
    record_case(_case(RULES_SAY), "heldout", _cascade(tmp_path, SentenceChat({})))
    kinds = {r["kind"] for r in records(tmp_path)}
    assert kinds == {"eval_turn", "eval_answer"}


def _run_main(tmp_path: Path, out: str, *flags: str) -> int:
    cases = tmp_path / "cases"
    args = ["replay", "--cache", str(tmp_path / "cache.jsonl"), "--out", str(tmp_path / out),
            "--cases", str(cases), "--splits", "heldout", *flags]  # fmt: skip
    return main(args)


@pytest.fixture
def cached(tmp_path: Path) -> Path:
    root = write_cases(tmp_path / "cases", "heldout", [credit_case()])
    record_splits(root, ["heldout"], None, bench(tmp_path, SentenceChat({normalize(SAY): CREDIT})))
    return tmp_path


def _kinds(out: Path) -> set[str]:
    lines = (out / "traces.jsonl").read_text(encoding="utf-8").splitlines()
    return {json.loads(x)["kind"] for x in lines}


def test_run_file_names_the_system(cached: Path) -> None:
    assert _run_main(cached, "six", "--system", "cascade", "--no-probe") == 0
    run = json.loads((cached / "six" / "run.json").read_text(encoding="utf-8"))
    assert run["system"] == "cascade"
    assert run["rules_sha256"] == rules_sha256()
    kinds = {
        json.loads(x)["kind"] for x in (cached / "six" / "traces.jsonl").read_text().splitlines()
    }
    assert "eval_probe" not in kinds
    assert _run_main(cached, "five") == 0
    default = json.loads((cached / "five" / "run.json").read_text(encoding="utf-8"))
    assert default["system"] == "llm"
    assert "rules_sha256" not in default
    kinds = {
        json.loads(x)["kind"] for x in (cached / "five" / "traces.jsonl").read_text().splitlines()
    }
    assert "eval_probe" in kinds


def test_cache_lines_counts_a_missing_file_as_zero(tmp_path: Path) -> None:
    assert cache_lines(tmp_path / "none.jsonl") == 0
    (tmp_path / "c.jsonl").write_text("a\nb\n", encoding="utf-8")
    assert cache_lines(tmp_path / "c.jsonl") == 2

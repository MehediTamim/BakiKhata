"""Tests for the ablation scorer command; run folders are synthetic."""

import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from eval.check_verified import problem
from eval.label_sheet import VERIFIER

from eval import run_ablation
from tests.eval.ablation_helpers import followup, probe, single_lines, turn

SHOP = Path(__file__).parents[2] / "eval" / "cases" / "shop.json"
HEADINGS = [
    "# Ablation: runs 1 to 5 and the direction policy (run 10)",
    "## Run facts",
    "## Ablation: heldout",
    "## Ablation: all scored splits",
    "## Paired comparisons (exact McNemar)",
    "## LLM alone: validity and accuracy",
    "## Direction policy (run 10)",
    "## Intents (run 1 and run 5)",
    "## Confusion matrix (run 5)",
    "## Draft and final accuracy (run 5)",
    "## Follow-ups",
    "## Safety",
    "## Latency, tokens and budgets",
    "## Not measured",
]


Build = Callable[..., Path]


@pytest.fixture
def build(tmp_path: Path) -> Build:
    def _build(
        verified: str | None = VERIFIER,
        splits: tuple[str, ...] = ("heldout", "followups"),
        drop_probe: bool = False,
    ) -> Path:
        cases = tmp_path / "cases"
        cases.mkdir(exist_ok=True)
        shutil.copy(SHOP, cases / "shop.json")
        (cases / "heldout.jsonl").write_text(
            single_lines(verified, "SAYTEXT একটি"), encoding="utf-8"
        )
        (cases / "followups.jsonl").write_text(followup(verified), encoding="utf-8")
        run = tmp_path / "run"
        run.mkdir(exist_ok=True)
        meta = {
            "splits": list(splits),
            "limit": None,
            "model": "qwen3:4b-instruct",
            "digest": "d1",
            "prompt_sha256": "p1",
            "options": {"seed": 1},
            "cases": {s: 3 for s in splits},
        }
        (run / "run.json").write_text(json.dumps(meta), encoding="utf-8")
        lines = []
        for i in (1, 2, 3):
            cid = f"ho-000{i}"
            if not (drop_probe and i == 3):
                lines.append(probe(cid, "heldout", 0, "add_payment" if i == 2 else "add_credit"))
            reply: dict[str, Any] = {"amount": 600} if i == 3 else {}
            lines += [turn(cid, "heldout", 0, **reply), turn(cid, "heldout", 0, "eval_answer")]
        lines += [probe("fu-0001", "followups", 1), turn("fu-0001", "followups", 1)]
        (run / "traces.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return run

    return _build


def _go(run: Path, tmp_path: Path) -> int:
    return run_ablation.main(
        [str(run), "--cases", str(tmp_path / "cases"), "--report", str(tmp_path / "r.md")]
    )


def _section(text: str, heading: str) -> str:
    return text.split(heading + "\n", 1)[1].split("\n## ", 1)[0]


def test_ablation_numbers_on_a_tiny_run(build: Build, tmp_path: Path) -> None:
    assert _go(build(), tmp_path) == 0
    held = _section((tmp_path / "r.md").read_text(encoding="utf-8"), "## Ablation: heldout")
    rows = {
        line.split("|")[1].strip(): line for line in held.splitlines() if line.startswith("| r")
    }
    assert "2/3" in rows["r1"]  # r1 is wrong only on the case whose intent flips
    assert "2/3" in rows["r5"]  # r5 is wrong only on the case with amount 600
    assert rows["r1"].split("|")[-7].strip() == "1"  # one wrong-direction draft


def test_unverified_gated_split_refuses(
    build: Build, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _go(build(verified=None), tmp_path) == 1
    assert not (tmp_path / "r.md").exists()
    assert "unverified" in capsys.readouterr().out


def test_train_split_needs_no_verification(build: Build, tmp_path: Path) -> None:
    run = build(verified=None, splits=("train",))
    (tmp_path / "cases" / "train.jsonl").write_text(
        single_lines(None, "SAYTEXT").replace("ho-", "tr-"), encoding="utf-8"
    )
    traces = (run / "traces.jsonl").read_text(encoding="utf-8").replace("ho-", "tr-")
    traces = traces.replace('"heldout"', '"train"')
    (run / "traces.jsonl").write_text(
        "\n".join(x for x in traces.splitlines() if "fu-0001" not in x) + "\n", encoding="utf-8"
    )
    assert _go(run, tmp_path) == 0


def test_incomplete_run_is_refused(
    build: Build, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _go(build(drop_probe=True), tmp_path) == 2
    assert "run incomplete: ho-0003 turn 0" in capsys.readouterr().out
    assert not (tmp_path / "r.md").exists()


def test_a_limited_run_scores_only_the_cases_it_recorded(build: Build, tmp_path: Path) -> None:
    run = build(drop_probe=True)  # the third held-out case was never probed
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    (run / "run.json").write_text(json.dumps({**meta, "limit": 2}), encoding="utf-8")
    assert _go(run, tmp_path) == 0


def test_report_has_every_section_in_order(build: Build, tmp_path: Path) -> None:
    _go(build(), tmp_path)
    text = (tmp_path / "r.md").read_text(encoding="utf-8")
    found = re.findall(r"^#{1,2} .*$", text, flags=re.M)
    assert [h for h in found if h in HEADINGS] == HEADINGS


def test_report_holds_numbers_not_text(build: Build, tmp_path: Path) -> None:
    _go(build(), tmp_path)
    text = (tmp_path / "r.md").read_text(encoding="utf-8")
    shop = json.loads(SHOP.read_text(encoding="utf-8"))
    assert "SAYTEXT" not in text and "অন্য কথা" not in text
    assert not any(c["name_bn"] in text or c["name_latin"] in text for c in shop)


def test_report_is_deterministic(build: Build, tmp_path: Path) -> None:
    run = build()
    _go(run, tmp_path)
    first = (tmp_path / "r.md").read_bytes()
    _go(run, tmp_path)
    assert (tmp_path / "r.md").read_bytes() == first


def test_check_verified_problem_takes_a_folder(build: Build, tmp_path: Path) -> None:
    build()
    assert problem("heldout", tmp_path / "cases") == 0
    assert problem("nothing", tmp_path / "cases") == "missing or empty: nothing.jsonl"

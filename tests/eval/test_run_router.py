"""The router report on a tiny synthetic run: numbers, sections, refusals, determinism."""

import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from eval.run_router import main

from eval import check_verified, label_sheet
from tests.eval.ablation_helpers import turn

SHOP = Path(__file__).parents[2] / "eval" / "cases" / "shop.json"
SAYS = ["SAY-ONE", "SAY-TWO", "SAY-THREE", "SAY-FOUR"]
GOLDS = [("add_credit", "do"), ("balance", "do"), ("other", "decline"), ("add_payment", "do")]
RULES = ["add_credit", None, None, "add_credit"]
HEADINGS = [
    "Run facts", "Configurations", "Tiers in the cascade", "Rules patterns",
    "Cascade against always-LLM", "Per intent", "Confusion matrix (cascade)", "Out of scope",
    "By split, language and tag", "Turns without a gold intent", "Not measured",
]  # fmt: skip


@dataclass(frozen=True)
class Opts:
    split: str = "heldout"
    verified: str | None = label_sheet.VERIFIER
    tiers: tuple[str, ...] = ("rules", "llm")
    tags: list[str] = field(default_factory=lambda: ["clean"])


def case(n: int, opts: Opts) -> str:
    intent, behaviour = GOLDS[n - 1]
    entry = intent.startswith("add_")
    expect = {"behaviour": behaviour, "intent": intent, "amount": 500 if entry else None,
              "customer": None if intent == "other" else "c01", "ask_for": None,
              "new_customer_name": None}  # fmt: skip
    body = {"id": f"ho-{n:04d}", "say": SAYS[n - 1], "language": "bangla", "tags": opts.tags,
            "group_id": "g1", "source": "blind", "verified_by": opts.verified,
            "expect": expect}  # fmt: skip
    return json.dumps(body, ensure_ascii=False)


def trace(n: int, split: str, rules: str | None, llm: str) -> str:
    fields = {"case_id": f"ho-{n:04d}", "split": split, "turn": 0,
              "rules.outcome": "answered" if rules else "abstained", "rules.intent": rules,
              "rules.pattern": "p.one" if rules else None,
              "rules.reason": None if rules else "no_match",
              "llm.outcome": "valid_first", "llm.intent": llm}  # fmt: skip
    span = {"name": "llm.intent", "ms": 3000, "fields": {
        "model_ms": 3000.0, "prompt_tokens": 40, "output_tokens": 20}}  # fmt: skip
    return json.dumps({"kind": "router_probe", "fields": fields, "spans": [span]})


def build(tmp: Path, opts: Opts = Opts()) -> list[str]:
    cases, run, split = tmp / "cases", tmp / "run", opts.split
    cases.mkdir()
    run.mkdir()
    (cases / "shop.json").write_text(SHOP.read_text(encoding="utf-8"), encoding="utf-8")
    lines = [case(i, opts) for i in range(1, 5)]
    (cases / f"{split}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rows = [trace(i + 1, split, RULES[i], GOLDS[i][0]) for i in range(4)]
    (run / "traces.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")
    meta = {"splits": [split], "tiers": list(opts.tiers), "model": "m", "digest": "d",
            "prompt_sha256": "p", "rules_sha256": "r", "options": None,
            "cases": {split: 4}, "skipped_multi_turn": {split: 0}, "dev_sample": None}  # fmt: skip
    (run / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    return ["--cases", str(cases), str(run), "--report", str(tmp / "r.md")]


def report(tmp: Path) -> str:
    return (tmp / "r.md").read_text(encoding="utf-8")


def run_ok(tmp_path: Path, opts: Opts = Opts()) -> str:
    assert main(build(tmp_path, opts)) == 0
    return report(tmp_path)


def test_config_numbers_on_a_tiny_run(tmp_path: Path) -> None:
    text = run_ok(tmp_path)
    table = text.split("## Configurations")[1].split("## Tiers")[0]
    rows = {ln.split("|")[1].strip(): ln for ln in table.splitlines() if ln.startswith("| ")}
    assert "4/4" in rows["always_llm"] and "60.0" in rows["always_llm"]
    assert "1/4" in rows["rules_only"]
    assert "3/4" in rows["cascade"] and "2/4" in rows["cascade"] and "30.0" in rows["cascade"]
    assert "| rules | answered 2/4 | 1/2 " in text and "wrong 1" in text


def test_mcnemar_and_verdict(tmp_path: Path) -> None:
    text = run_ok(tmp_path)
    assert "b (cascade right, always-LLM wrong): 0" in text
    assert "c (always-LLM right, cascade wrong): 1" in text
    assert "intent accuracy: worse (3/4 vs 4/4)" in text
    assert "median: faster" in text and "mean: faster" in text


def test_tag_rows_need_five_turns(tmp_path: Path) -> None:
    text = run_ok(tmp_path, Opts(tags=["clean", "typo"]))
    assert "| split: heldout |" in text and "| language: bangla |" in text
    assert "| tag: typo |" not in text
    other = tmp_path / "other"
    other.mkdir()
    assert "| tag: balance_both_sides |" in run_ok(
        other, Opts(tags=["clean", "balance_both_sides"])
    )


def test_unverified_gated_split_refuses(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(build(tmp_path, Opts(verified=None))) == 1
    assert "unverified" in capsys.readouterr().out
    assert not (tmp_path / "r.md").exists()


def test_rules_only_run_writes_the_dev_report(tmp_path: Path) -> None:
    text = run_ok(tmp_path, Opts("train", None, ("rules",)))
    assert text.startswith("# Rules tier on train (dev data)")
    assert "labels verified: not required (train)" in text
    headings = [ln[3:] for ln in text.splitlines() if ln.startswith("## ")]
    assert headings == ["Run facts", "Configurations", "Rules patterns", "Not measured"]
    assert "always_llm" not in text


def test_incomplete_run_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = build(tmp_path)
    traces = tmp_path / "run" / "traces.jsonl"
    traces.write_text("\n".join(traces.read_text(encoding="utf-8").splitlines()[:3]) + "\n")
    assert main(argv) == 2
    assert "ho-0004" in capsys.readouterr().out


def test_report_has_every_section_in_order(tmp_path: Path) -> None:
    text = run_ok(tmp_path)
    assert text.startswith("# Router comparison (run 7)")
    assert [ln[3:] for ln in text.splitlines() if ln.startswith("## ")] == HEADINGS
    assert "labels verified: yes" in text


def test_report_holds_numbers_not_text(tmp_path: Path) -> None:
    text = run_ok(tmp_path)
    assert not any(say in text for say in SAYS)
    assert "ho-0004" in text  # a wrong rules answer is named by case id and pattern id


def test_report_is_deterministic(tmp_path: Path) -> None:
    first = run_ok(tmp_path)
    assert main(build_again(tmp_path)) == 0
    assert report(tmp_path) == first


def build_again(tmp_path: Path) -> list[str]:
    return [
        "--cases",
        str(tmp_path / "cases"),
        str(tmp_path / "run"),
        "--report",
        str(tmp_path / "r.md"),
    ]


def test_check_verified_problem_takes_a_folder(tmp_path: Path) -> None:
    (tmp_path / "shop.json").write_text(SHOP.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "heldout.jsonl").write_text(case(1, Opts(verified=None)) + "\n")
    assert check_verified.problem("heldout", tmp_path) == 1
    assert check_verified.problem("adversarial", tmp_path) == "missing or empty: adversarial.jsonl"


def system_run(folder: Path, system: str) -> str:
    folder.mkdir()
    meta = {"splits": ["heldout"], "system": system, "model": "m", "digest": "d"}
    (folder / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    rows = [turn(f"ho-{n:04d}", "heldout", 0) for n in range(1, 5)]
    (folder / "traces.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return str(folder)


def test_system_flag_appends_run6_before_not_measured(tmp_path: Path) -> None:
    argv = build(tmp_path)
    five, six = system_run(tmp_path / "r5", "llm"), system_run(tmp_path / "r6", "cascade")
    assert main([*argv, "--system", five, six]) == 0
    headings = [ln[3:] for ln in report(tmp_path).splitlines() if ln.startswith("## ")]
    assert headings[-2:] == ["Run 6: the full system with the cascade", "Not measured"]


def test_system_flag_refuses_two_plain_runs(tmp_path: Path) -> None:
    argv = build(tmp_path)
    five = system_run(tmp_path / "r5", "llm")
    assert main([*argv, "--system", five, five]) == 2
    assert not (tmp_path / "r.md").exists()

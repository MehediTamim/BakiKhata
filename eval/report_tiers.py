"""Report sections that compose the ablation (runs 1 to 5, 10) and router (run 7) tables
already written by the ablation and router runs. Each says NOT RUN when its run folder is
missing."""

import json
from pathlib import Path

from eval.ablation_tables import ablation_table, direction_table, mcnemar_table
from eval.load import load_cases
from eval.report_sections import comparison_section, not_run
from eval.router_rows import load_router_traces
from eval.router_scores import CONFIGS, gold_turns, intent_right, join_router, prediction
from eval.router_tables import config_table, tier_table
from eval.run_ablation import join
from eval.schema import Case
from eval.trace_rows import load_traces


def _splits(run_dir: Path, cases_dir: Path) -> dict[str, list[Case]]:
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    return {s: load_cases(cases_dir / f"{s}.jsonl") for s in run["splits"]}


def ablation_sections(run_dir: Path, cases_dir: Path) -> list[str]:
    head = ["## Ablation: runs 1 to 5", ""]
    if not (run_dir / "run.json").exists():
        return [*head, *not_run("eval/runs/ablation")]
    probes, turns = load_traces(run_dir / "traces.jsonl")
    rows = join(_splits(run_dir, cases_dir), probes, turns)
    return [
        *head,
        *ablation_table(rows),
        "",
        "### Adjacent pairs (exact McNemar)",
        "",
        *mcnemar_table(rows),
        "",
        "## Direction policies (run 10)",
        "",
        *direction_table(rows),
    ]


def router_sections(runs: Path, cases_dir: Path) -> list[str]:
    head = ["## Router comparison (run 7)", ""]
    run_dir = runs / "router"
    if not (run_dir / "run.json").exists():
        return [*head, *not_run("eval/runs/router")]
    cases = _splits(run_dir, cases_dir)
    rows = join_router(cases, load_router_traces(run_dir / "traces.jsonl"))
    gold = gold_turns(rows)
    cascade = [intent_right(prediction(s.row, "cascade"), s.gold) for s in gold]
    always = [intent_right(prediction(s.row, "always_llm"), s.gold) for s in gold]
    return [
        *head,
        *config_table(rows, CONFIGS),
        "",
        "### Tiers in the cascade",
        "",
        *tier_table(rows),
        "",
        "### Cascade against always-LLM (intent right)",
        "",
        *comparison_section(cascade, always, ("cascade", "always-LLM")),
    ]

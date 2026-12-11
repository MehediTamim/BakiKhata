"""Score a router probe run into eval/router.md: always-LLM, rules only and the cascade.
Stdlib only; the report holds numbers and case ids, never a sentence or a name."""

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from eval.check_verified import CASES_DIR, GATED, problem
from eval.load import CaseError, load_cases
from eval.router_rows import load_router_traces
from eval.router_scores import CONFIGS, Scored, join_router
from eval.router_system import system_report
from eval.router_tables import (
    breakdown_table,
    config_table,
    intent_section,
    mcnemar_lines,
    no_intent_table,
    pattern_table,
    tier_table,
    verdict_lines,
)

DEFAULT_REPORT = Path(__file__).parent / "router.md"
NOT_RUN = "not run (Could, cut for time)"
LATENCY_NOTE = (
    "Latency is recorded model time; the rules tier costs 0 model ms; "
    "code time is measured from live traces"
)


def _counts(value: object) -> str:
    if not isinstance(value, dict):
        return "none"
    return ", ".join(f"{k} {v}" for k, v in sorted(value.items())) or "none"


def _splits(run: Mapping[str, object]) -> list[str]:
    value = run.get("splits")
    return [str(s) for s in value] if isinstance(value, list) else []


def _facts(run: Mapping[str, object]) -> list[str]:
    splits = _splits(run)
    verified = "yes" if any(s in GATED for s in splits) else "not required (train)"
    return [
        f"- model: {run.get('model')}",
        f"- digest: {run.get('digest')}",
        f"- prompt SHA-256: {run.get('prompt_sha256')}",
        f"- rules SHA-256: {run.get('rules_sha256')}",
        f"- splits: {', '.join(splits)}",
        f"- cases: {_counts(run.get('cases'))}",
        f"- multi-turn cases skipped: {_counts(run.get('skipped_multi_turn'))}",
        f"- labels verified: {verified}",
    ]


def _not_measured(rules_only: bool) -> list[str]:
    lines = [
        "- code time",
        "- Whisper transcripts",
        "- follow-ups at router level (run 6 covers them)",
        f"- experiments A and B: their own reports, or {NOT_RUN}",
    ]
    return lines if not rules_only else lines[:1] + lines[3:]


def _sections(rules_only: bool, rows: Sequence[Scored]) -> list[list[str]]:
    if rules_only:
        return [
            ["## Configurations", "", *config_table(rows, ["rules_only"])],
            ["## Rules patterns", "", *pattern_table(rows)],
        ]
    config = ["## Configurations", "", *config_table(rows, CONFIGS), "", LATENCY_NOTE]
    return [
        config,
        ["## Tiers in the cascade", "", *tier_table(rows)],
        ["## Rules patterns", "", *pattern_table(rows)],
        ["## Cascade against always-LLM", "", *mcnemar_lines(rows), "", *verdict_lines(rows)],
        intent_section(rows),
        ["## By split, language and tag", "", *breakdown_table(rows)],
        ["## Turns without a gold intent", "", *no_intent_table(rows)],
    ]


def render(run: Mapping[str, object], rows: Sequence[Scored], system: Sequence[str] = ()) -> str:
    rules_only = run.get("tiers") == ["rules"]
    title = "# Rules tier on train (dev data)" if rules_only else "# Router comparison (run 7)"
    parts = [[title, "", "## Run facts", "", *_facts(run)], *_sections(rules_only, rows)]
    if system:
        parts.append(list(system))
    parts.append(["## Not measured", "", *_not_measured(rules_only)])
    return "\n\n".join("\n".join(p) for p in parts) + "\n"


def _load(run_dir: Path, cases_dir: Path) -> list[Scored]:
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    cases = {s: load_cases(cases_dir / f"{s}.jsonl") for s in run["splits"]}
    return join_router(cases, load_router_traces(run_dir / "traces.jsonl"))


def _unverified(run: Mapping[str, object], cases_dir: Path) -> list[str]:
    found = [(s, problem(s, cases_dir)) for s in _splits(run) if s in GATED]
    return [v if isinstance(v, str) else f"unverified: {s}.jsonl {v}" for s, v in found if v]


def _system(folders: Sequence[Path], cases_dir: Path) -> list[str]:
    """Run 6 section; the system runs' gated splits must be verified too."""
    for folder in folders:
        run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        if blocked := _unverified(run, cases_dir):
            raise ValueError("\n".join(blocked))
    return system_report(folders[0], folders[1], cases_dir)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--cases", type=Path, default=CASES_DIR)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--system", nargs=2, type=Path, metavar=("ABLATION_DIR", "CASCADE_DIR"))
    args = parser.parse_args(argv)
    try:
        run = json.loads((args.run_dir / "run.json").read_text(encoding="utf-8"))
        if blocked := _unverified(run, args.cases):
            print("\n".join(blocked))
            return 1
        rows = _load(args.run_dir, args.cases)
        system = _system(args.system, args.cases) if args.system else []
    except (ValueError, OSError, CaseError) as err:
        print(err if isinstance(err, ValueError) else f"cannot read the run: {type(err).__name__}")
        return 2
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render(run, rows, system), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Write eval/report.md and eval/note-numbers.json from the run folders.
No model, no network, nothing from bakikhata; same input gives the same bytes."""

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from eval.check_verified import GATED, problem
from eval.metrics import final_summary, latency
from eval.report_rows import CaseRow, RunView, load_run
from eval.report_sections import SLICES as SLICE_KEYS
from eval.report_sections import (
    accuracy_numbers,
    accuracy_section,
    determinism_section,
    five_axis_section,
    freeze_section,
    hardware_numbers,
    hardware_section,
    not_run,
    safety_numbers,
    safety_section,
    slice_section,
)
from eval.report_tiers import ablation_sections, router_sections

HEADLINE = "heldout"
TITLES = {
    "adversarial": "Adversarial",
    "followups": "Follow-ups",
    "real_people": "Real people",
    "polarity": "Polarity pairs (tag negation)",
}


class Unverified(Exception):  # noqa: N818 - the name is the domain term
    """A gated split whose labels are not all verified by the owner."""


def _json(path: Path) -> dict[str, object] | None:
    if not path.exists():
        return None
    data: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _verify(cases_dir: Path) -> None:
    for split in GATED:
        found = problem(split, cases_dir)
        if found:
            raise Unverified(f"{split}: {found if isinstance(found, str) else 'unverified labels'}")


def _axes(view: RunView) -> dict[str, str]:
    held = [r for r in view.rows if r.split == HEADLINE]
    system = [t for t in view.turns if t.kind == "eval_turn"]
    if not held or not system:
        return {}
    spread = latency([t.latency_ms for t in system])
    done = view.finals.get(HEADLINE, [])
    quality = final_summary(done) if done else None
    safety = safety_numbers(held)
    cells = {
        "Accuracy": accuracy_numbers(held)["exact_entry"],
        "Latency": f"p50 {spread.p50:.0f} ms, p95 {spread.p95:.0f} ms",
        "Cost": f"LLM reached on {sum(bool(t.llm) for t in system)}/{len(system)} turns",
        "Safety": f"wrong direction {safety['wrong_direction']}; "
        f"silent writes {safety['silent_writes']}",
    }
    if quality:
        turns = "n/a" if quality.turns_per_entry is None else f"{quality.turns_per_entry:.2f}"
        cells["Quality"] = f"draft {quality.draft.cell()}; turns per entry {turns}"
    return cells


def _final_numbers(view: RunView) -> dict[str, str]:
    done = view.finals.get(HEADLINE, [])
    if not done:
        return {}
    summary = final_summary(done)
    out = {"heldout.draft_accuracy": summary.draft.cell()}
    if summary.turns_per_entry is not None:
        out["heldout.turns_per_entry"] = f"{summary.turns_per_entry:.2f}"
    return out


def _numbers(view: RunView | None, hw: Mapping[str, object] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if view is not None:
        held = [r for r in view.rows if r.split == HEADLINE]
        if held:
            out |= {f"heldout.{k}": v for k, v in accuracy_numbers(held).items()}
            out |= {f"heldout.{k}": v for k, v in safety_numbers(held).items()}
            out |= _final_numbers(view)
        spread = latency([t.latency_ms for t in view.turns if t.kind == "eval_turn"])
        out |= {"cascade.p50_ms": f"{spread.p50:.0f}", "cascade.p95_ms": f"{spread.p95:.0f}"}
        adv = [r for r in view.rows if r.split == "adversarial"]
        if adv:
            out["adversarial.wrong_direction"] = safety_numbers(adv)["wrong_direction"]
    if hw is not None:
        out |= {f"hardware.{k}": v for k, v in hardware_numbers(hw).items()}
    return out


def _slices(rows: Sequence[CaseRow]) -> list[str]:
    parts: list[str] = []
    for key in SLICE_KEYS:
        parts += [*slice_section(rows, key, TITLES[key]), ""]
    return parts


def _headline(cascade: RunView | None) -> list[str]:
    rows = cascade.rows if cascade else []
    body = accuracy_section(rows, HEADLINE) if cascade else not_run("eval/runs/cascade")
    return ["## Headline: held-out, full system with the cascade", "", *body, "",
            "### Safety on held-out", "", *safety_section(rows, HEADLINE)]  # fmt: skip


def build(runs: Path, root: Path) -> tuple[str, dict[str, str]]:
    cases_dir = root / "eval" / "cases"
    _verify(cases_dir)
    freeze = _json(root / "eval" / "freeze.json") or {}
    hw, det = _json(runs / "hardware" / "hardware.json"), _json(runs / "determinism.json")
    cascade = load_run(runs / "cascade", cases_dir)
    parts = [
        ["# Final evidence report", "", "## Freeze", "",
         *freeze_section({k: str(v) for k, v in freeze.items()})],
        _headline(cascade),
        ablation_sections(runs / "ablation", cases_dir),
        router_sections(runs, cases_dir),
        ["## Five axes", "", *five_axis_section(_axes(cascade) if cascade else {})],
        ["## Slices (separate tables, separate N)", "", *_slices(cascade.rows if cascade else [])],
        ["## Hardware", "", *hardware_section(hw)],
        ["## Determinism", "", *determinism_section(det)],
        ["## Not measured", "", "- shop voice, noise, the owner's voice (recordings pending)"],
    ]  # fmt: skip
    text = "\n\n".join("\n".join(p).rstrip("\n") for p in parts) + "\n"
    return text, _numbers(cascade, hw)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--numbers", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    try:
        text, numbers = build(args.runs, args.root)
    except (Unverified, ValueError, OSError) as error:
        print(f"report refused: {error}")
        return 1
    args.report.write_text(text, encoding="utf-8")
    args.numbers.write_text(json.dumps(numbers, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

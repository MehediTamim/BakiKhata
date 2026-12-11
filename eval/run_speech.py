"""Score a Whisper run on BanSpeech and write the markdown report.
The report holds ids and numbers only: BanSpeech is CC BY-NC, text stays in eval/raw."""

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from eval.speech_metrics import mcnemar_exact, numeral_form, wilson
from eval.speech_rows import ClipLabel, ClipResult, load_labels, load_run
from eval.speech_summary import (
    NUMBER_CLIPS,
    PipelineSummary,
    clip_errors,
    exact_by_clip,
    speech_pairs,
    summarize,
)

DEFAULT_REPORT = Path(__file__).resolve().parent / "speech-public.md"
SCOPE = (
    "real voices, general Bangla (13 domains), no shop sentences; "
    "contamination with the fine-tune's training data not verified"
)


def _pct(k: int, n: int) -> str:
    return f"{100 * k / n:.1f}%" if n else "n/a"


def _setup(run: Mapping[str, object], name: str) -> str:
    """Say what a pipeline changes, e.g. "raw (no filters, no VAD)", from the run line."""
    flags = run["pipelines"][name]  # type: ignore[index]
    filters = "filters" if flags.get("filters") else "no filters"
    vad = "VAD" if flags.get("vad") else "no VAD"
    joiner = " + " if flags.get("filters") and flags.get("vad") else ", "
    return f"{name} ({filters}{joiner}{vad})"


def _header(run: Mapping[str, object]) -> list[str]:
    model = Path(str(run.get("model", ""))).name
    setups = "; ".join(_setup(run, name) for name in run["pipelines"])  # type: ignore[attr-defined]
    return [
        "# Speech scorer: BanSpeech public clips",
        "",
        f"- Scope: {SCOPE}.",
        f"- Run: {run.get('started_at')}, model `{model}`, {run.get('threads')} threads, "
        f"{run.get('compute_type')}, filters `{run.get('filters')}`.",
        f"- Decode: `{json.dumps(run.get('decode'), sort_keys=True)}`.",
        f"- Pipelines: {setups}.",
        "- Timing: p50/p95/max cover every clip that was decoded; "
        "the realtime factor covers heard clips only.",
        "",
    ]


def _table(sums: Sequence[PipelineSummary]) -> list[str]:
    out = [
        "| pipeline | heard | no-speech | WER | CER | exact (Wilson 95%) | rejected right | "
        "false rejects | p50 s | p95 s | max s | realtime |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in sums:
        lo, hi = wilson(s.exact, s.speech_clips)
        out.append(
            f"| {s.pipeline} | {s.heard}/{s.speech_clips} | {s.no_speech} "
            f"| {_pct(s.word_edits, s.ref_words)} | {_pct(s.char_edits, s.ref_chars)} "
            f"| {s.exact}/{s.speech_clips} ({100 * lo:.1f}-{100 * hi:.1f}%) "
            f"| {s.right_rejects}/{s.expected_rejects} | {s.false_rejects}/{s.speech_clips} "
            f"| {s.p50_s:.2f} | {s.p95_s:.2f} | {s.max_s:.2f} | {s.realtime_factor:.2f} |"
        )
    return [*out, ""]


def _mcnemar(
    run: Mapping[str, object], labels: Mapping[str, ClipLabel], results: Sequence[ClipResult]
) -> list[str]:
    raw = exact_by_clip(labels, results, "raw")
    filtered = exact_by_clip(labels, results, "filtered")
    b = sum(ok and not filtered.get(i, False) for i, ok in raw.items())
    c = sum(ok and not raw.get(i, False) for i, ok in filtered.items())
    return [
        f"## {_setup(run, 'raw')} vs {_setup(run, 'filtered')}",
        "",
        f"Exact match. Raw only exact b={b}, filtered only exact c={c}, "
        f"exact McNemar p={mcnemar_exact(b, c):.4f}.",
        "",
    ]


def _per_domain(
    labels: Mapping[str, ClipLabel], results: Sequence[ClipResult], names: Sequence[str]
) -> list[str]:
    totals: dict[tuple[str, str], tuple[int, int]] = {}
    for name in names:
        for lab, res in speech_pairs(labels, results, name):
            edits, refs = clip_errors(lab, res)[1]
            old = totals.get((lab.domain, name), (0, 0))
            totals[(lab.domain, name)] = (old[0] + edits, old[1] + refs)
    out = [
        "## CER per domain",
        "",
        "| domain | " + " | ".join(names) + " |",
        "|---|" + "---|" * len(names),
    ]
    for domain in sorted({d for d, _ in totals}):
        cells = (_pct(*totals.get((domain, n), (0, 0))) for n in names)
        out.append(f"| {domain} | " + " | ".join(cells) + " |")
    return [*out, ""]


def _numerals(
    labels: Mapping[str, ClipLabel], results: Sequence[ClipResult], sums: Sequence[PipelineSummary]
) -> list[str]:
    out = ["## Numeral form", ""]
    out += [f"- {s.pipeline}: {s.digits_in_hypotheses} heard clips with digits." for s in sums]
    out += ["", "| clip (filtered) | numeral form | CER |", "|---|---|---|"]
    by_id = {r.id: r for r in results if r.pipeline == "filtered"}
    for cid in NUMBER_CLIPS:
        res = by_id.get(cid)
        if res is None or cid not in labels:
            out.append(f"| {cid} | not run | n/a |")
            continue
        heard = res.outcome == "heard"
        form = numeral_form(res.text or "").value if heard else res.outcome
        out.append(f"| {cid} | {form} | {_pct(*clip_errors(labels[cid], res)[1])} |")
    return [*out, ""]


def _stats(values: Sequence[float]) -> str:
    if not values:
        return "none"
    return f"mean {sum(values) / len(values):.3f}, min {min(values):.3f}, max {max(values):.3f}"


def _confidence(labels: Mapping[str, ClipLabel], results: Sequence[ClipResult]) -> list[str]:
    exact = exact_by_clip(labels, results, "filtered")
    groups: dict[bool, list[float]] = {True: [], False: []}
    for lab, res in speech_pairs(labels, results, "filtered"):
        if res.confidence is not None:
            groups[exact[lab.id]].append(res.confidence)
    return [
        "## Confidence (filtered)",
        "",
        "Informative only: the threshold is set on shop clips (part B).",
        "",
        f"- exact ({len(groups[True])}): {_stats(groups[True])}",
        f"- not exact ({len(groups[False])}): {_stats(groups[False])}",
        "",
    ]


def render(
    run: Mapping[str, object], labels: Mapping[str, ClipLabel], results: Sequence[ClipResult]
) -> str:
    names = list(run["pipelines"])  # type: ignore[call-overload]
    sums = [summarize(labels, results, n) for n in names]
    parts = [*_header(run), *_table(sums)]
    if {"raw", "filtered"} <= set(names):
        parts += _mcnemar(run, labels, results)
    parts += _per_domain(labels, results, names)
    parts += _numerals(labels, results, sums)
    parts += _confidence(labels, results)
    return "\n".join(parts)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args(argv)
    try:
        labels = load_labels(args.root)
        run, results = load_run(args.run, labels)
    except (ValueError, KeyError, OSError) as err:
        print(f"bad run file: {err}", file=sys.stderr)
        return 1
    args.report.write_text(render(run, labels, results), encoding="utf-8")
    print(f"wrote {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

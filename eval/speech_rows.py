"""Row types and loaders for BanSpeech labels and Whisper run files.
Loaders fail loudly with the 1-based line or the id, so a bad run never scores."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

_FIELDS = "kind id pipeline outcome reason text avg_logprob no_speech_prob confidence"
CLIP_KEYS = frozenset(f"{_FIELDS} audio_s speech_s decode_s prep_s".split())
OUTCOMES = frozenset({"heard", "no_speech", "rejected"})
REASONS = frozenset({"too_large", "too_long", "unreadable"})
_MODEL_FIELDS = ("avg_logprob", "no_speech_prob", "audio_s", "speech_s", "decode_s")


@dataclass(frozen=True, slots=True)
class ClipLabel:
    id: str
    domain: str
    transcript: str
    expected: str
    duration_s: float


@dataclass(frozen=True, slots=True)
class ClipResult:
    id: str
    pipeline: str
    outcome: str
    reason: str | None
    text: str | None
    confidence: float | None
    avg_logprob: float | None
    no_speech_prob: float | None
    audio_s: float | None
    speech_s: float | None
    prep_s: float
    decode_s: float | None


def load_labels(root: Path) -> dict[str, ClipLabel]:
    labels: dict[str, ClipLabel] = {}
    for manifest in sorted(root.rglob("manifest.jsonl")):
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row["id"] in labels:
                raise ValueError(f"duplicate label id {row['id']} in {manifest}")
            labels[row["id"]] = ClipLabel(
                id=row["id"],
                domain=row.get("domain", "over_cap"),
                transcript=row["transcript"],
                expected=row["expected"],
                duration_s=float(row["duration_s"]),
            )
    return labels


def _parse(line: str, number: int) -> dict[str, object]:
    try:
        row = json.loads(line)
    except json.JSONDecodeError as err:
        raise ValueError(f"line {number}: not JSON ({err.msg})") from err
    if not isinstance(row, dict):
        raise ValueError(f"line {number}: not a JSON object")
    return row


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _shape_problem(row: Mapping[str, object]) -> str | None:
    """Return what breaks the run-file contract for this outcome, or None."""
    outcome, text, conf = row["outcome"], row["text"], row["confidence"]
    if outcome == "heard":
        numbers = (*_MODEL_FIELDS, "confidence", "prep_s")
        ok = isinstance(text, str) and text.strip() != ""
        return None if ok and all(_is_number(row[k]) for k in numbers) else "bad heard row"
    if not _is_number(row["prep_s"]):
        return "prep_s is not a number"
    if outcome == "no_speech":
        ok = text == "" and conf is None
        return (
            None
            if ok and all(row[k] is None or _is_number(row[k]) for k in _MODEL_FIELDS)
            else "bad no_speech row"
        )
    model = (text, conf, *(row[k] for k in _MODEL_FIELDS))
    ok = row["reason"] in REASONS and all(v is None for v in model)
    return None if ok else "bad rejected row"


def _clip(row: dict[str, object], number: int, labels: Mapping[str, ClipLabel]) -> ClipResult:
    if row.keys() != CLIP_KEYS:
        diff = sorted(row.keys() ^ CLIP_KEYS)
        raise ValueError(f"line {number}: unknown or missing keys {diff}")
    if row["id"] not in labels:
        raise ValueError(f"line {number}: id {row['id']} is not in the manifests")
    if row["kind"] != "clip" or row["outcome"] not in OUTCOMES:
        raise ValueError(f"line {number}: bad kind or outcome")
    if row["outcome"] != "rejected" and row["reason"] is not None:
        raise ValueError(f"line {number}: a {row['outcome']} row carries a reason")
    problem = _shape_problem(row)
    if problem:
        raise ValueError(f"line {number}: {problem}")
    fields = {k: v for k, v in row.items() if k != "kind"}
    return ClipResult(**fields)  # type: ignore[arg-type]


def _check_complete(
    run: Mapping[str, object], labels: Mapping[str, ClipLabel], results: list[ClipResult]
) -> None:
    seen = {(r.id, r.pipeline) for r in results}
    pipelines = run.get("pipelines")
    if not isinstance(pipelines, dict) or not pipelines:
        raise ValueError("line 1: run line names no pipelines")
    for pipeline in pipelines:
        for clip_id in labels:
            if (clip_id, pipeline) not in seen:
                raise ValueError(f"clip {clip_id} is missing from pipeline {pipeline}")


def load_run(
    path: Path, labels: Mapping[str, ClipLabel]
) -> tuple[dict[str, object], list[ClipResult]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    run = _parse(lines[0], 1) if lines else {}
    if run.get("kind") != "run":
        raise ValueError("line 1: first line is not a run line")
    results: list[ClipResult] = []
    keys: set[tuple[str, str]] = set()
    for number, line in enumerate(lines[1:], start=2):
        result = _clip(_parse(line, number), number, labels)
        key = (result.id, result.pipeline)
        if key in keys or result.pipeline not in run.get("pipelines", {}):  # type: ignore[operator]
            raise ValueError(f"line {number}: duplicate or unknown pipeline for {result.id}")
        keys.add(key)
        results.append(result)
    _check_complete(run, labels, results)
    return run, results

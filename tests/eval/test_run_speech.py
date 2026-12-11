"""Tests for the speech summary and the report writer.
The report may hold ids and numbers, never reference or hypothesis text."""

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest
from eval.run_speech import DEFAULT_REPORT, main
from eval.speech_rows import ClipLabel, ClipResult
from eval.speech_summary import exact_by_clip, percentile, summarize

LABELS = {
    "a_000": ClipLabel("a_000", "a", "এক দুই তিন চার পাঁচ", "accepted", 2.0),
    "a_001": ClipLabel("a_001", "a", "আমি ভাত খাই", "accepted", 2.0),
    "over_cap_0": ClipLabel("over_cap_0", "over_cap", "ছয় সাত", "rejected_over_cap", 30.0),
}


def result(cid: str, text: str | None, **over: object) -> ClipResult:
    fields: dict[str, object] = {
        "id": cid, "pipeline": "filtered", "outcome": "heard", "reason": None, "text": text,
        "confidence": 0.9, "avg_logprob": -0.1, "no_speech_prob": 0.01, "audio_s": 2.0,
        "speech_s": 1.8, "prep_s": 0.1, "decode_s": 1.0,
    }  # fmt: skip
    return ClipResult(**(fields | over))  # type: ignore[arg-type]


def rejected(cid: str) -> ClipResult:
    return result(
        cid, None, outcome="rejected", reason="too_long", confidence=None, avg_logprob=None,
        no_speech_prob=None, audio_s=None, speech_s=None, decode_s=None,
    )  # fmt: skip


RESULTS = [result("a_000", "এক দুই তিন চার পাঁচ"), result("a_001", "আমি খাই"), rejected("over_cap_0")]


def test_summary_counts() -> None:
    s = summarize(LABELS, RESULTS, "filtered")
    assert (s.heard, s.exact) == (2, 1)
    assert (s.word_edits, s.ref_words) == (1, 8)
    assert (s.right_rejects, s.expected_rejects, s.false_rejects) == (1, 1, 0)
    assert exact_by_clip(LABELS, RESULTS, "filtered") == {"a_000": True, "a_001": False}


def test_no_speech_on_a_speech_clip_counts_every_reference_word() -> None:
    silent = result("a_000", "", outcome="no_speech", confidence=None)
    s = summarize(LABELS, [silent, RESULTS[1], RESULTS[2]], "filtered")
    assert (s.no_speech, s.heard) == (1, 1)
    assert s.word_edits == 5 + 1


def test_over_cap_rejected_for_another_reason_is_not_right() -> None:
    wrong = replace(RESULTS[2], reason="unreadable")
    s = summarize(LABELS, [*RESULTS[:2], wrong], "filtered")
    assert (s.right_rejects, s.expected_rejects) == (0, 1)


def test_percentile_is_nearest_rank() -> None:
    assert percentile([float(i) for i in range(1, 21)], 0.95) == 19
    assert percentile([3.0], 0.5) == 3.0


def manifest_line(r: ClipLabel) -> str:
    row: dict[str, object] = {
        "id": r.id, "transcript": r.transcript, "expected": r.expected, "duration_s": r.duration_s,
    }  # fmt: skip
    if r.domain != "over_cap":
        row["domain"] = r.domain
    return json.dumps(row, ensure_ascii=False)


def write_root(root: Path) -> None:
    (root / "over_cap").mkdir(parents=True)
    kept = [manifest_line(r) for r in LABELS.values() if r.domain != "over_cap"]
    (root / "manifest.jsonl").write_text("\n".join(kept), encoding="utf-8")
    (root / "over_cap" / "manifest.jsonl").write_text(
        manifest_line(LABELS["over_cap_0"]), encoding="utf-8"
    )


def as_line(r: ClipResult, pipeline: str) -> dict[str, object]:
    return {"kind": "clip", **{k: getattr(r, k) for k in r.__slots__}, "pipeline": pipeline}


def test_report_holds_numbers_not_text(tmp_path: Path) -> None:
    write_root(tmp_path)
    pipelines = {
        "raw": {"filters": False, "vad": False},
        "filtered": {"filters": True, "vad": True},
    }
    run = {
        "kind": "run", "started_at": "2026-12-11T00:00:00Z", "model": "/m/ct2", "threads": 6,
        "compute_type": "int8", "decode": {"beam_size": 5}, "filters": "f", "pipelines": pipelines,
    }  # fmt: skip
    lines = [run, *(as_line(r, p) for p in ("raw", "filtered") for r in RESULTS)]
    (tmp_path / "run.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in lines), encoding="utf-8"
    )
    out = tmp_path / "report.md"
    assert main([str(tmp_path), str(tmp_path / "run.jsonl"), "--report", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "| filtered |" in text
    assert "1/1" in text
    assert "- Pipelines: raw (no filters, no VAD); filtered (filters + VAD)." in text
    assert "## raw (no filters, no VAD) vs filtered (filters + VAD)" in text
    assert not re.search(r"[\u0980-\u09ff]", text)


def test_default_report_is_the_plan_name() -> None:
    assert DEFAULT_REPORT.name == "speech-public.md"
    assert DEFAULT_REPORT.parent.name == "eval"


def test_malformed_manifest_exits_with_a_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "manifest.jsonl").write_text("{not json", encoding="utf-8")
    code = main([str(tmp_path), str(tmp_path / "run.jsonl"), "--report", str(tmp_path / "r.md")])
    assert code == 1
    assert "bad" in capsys.readouterr().err


def test_report_says_what_the_timing_covers(tmp_path: Path) -> None:
    write_root(tmp_path)
    pipelines = {"filtered": {"filters": True, "vad": True}}
    run = {"kind": "run", "started_at": "t", "model": "/m", "threads": 6, "compute_type": "int8",
           "decode": {}, "filters": "f", "pipelines": pipelines}  # fmt: skip
    lines = [run, *(as_line(r, "filtered") for r in RESULTS)]
    (tmp_path / "run.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    out = tmp_path / "r.md"
    assert main([str(tmp_path), str(tmp_path / "run.jsonl"), "--report", str(out)]) == 0
    assert "heard clips only" in out.read_text(encoding="utf-8")

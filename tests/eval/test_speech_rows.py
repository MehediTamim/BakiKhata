"""Tests for loading BanSpeech labels and Whisper run files.
Every bad run file must raise ValueError naming the line or the missing id."""

import json
from pathlib import Path

import pytest
from eval.speech_rows import load_labels, load_run

RUN = {
    "kind": "run",
    "started_at": "2026-12-11T00:00:00Z",
    "model": "m",
    "threads": 6,
    "compute_type": "int8",
    "decode": {},
    "filters": "f",
    "pipelines": {
        "raw": {"filters": False, "vad": False},
        "filtered": {"filters": True, "vad": True},
    },
}


def clip(cid: str, pipeline: str, **over: object) -> dict[str, object]:
    row: dict[str, object] = {
        "kind": "clip", "id": cid, "pipeline": pipeline, "outcome": "heard", "reason": None,
        "text": "x y", "avg_logprob": -0.1, "no_speech_prob": 0.01, "confidence": 0.9,
        "audio_s": 2.0, "speech_s": 1.8, "decode_s": 1.0, "prep_s": 0.1,
    }  # fmt: skip
    return row | over


def write_root(root: Path) -> None:
    rows = [
        {
            "id": "a_000",
            "domain": "a",
            "transcript": "এক দুই",
            "expected": "accepted",
            "duration_s": 2.0,
        },
        {
            "id": "a_001",
            "domain": "a",
            "transcript": "তিন",
            "expected": "accepted",
            "duration_s": 1.0,
        },
    ]
    (root / "over_cap").mkdir(parents=True)
    (root / "manifest.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    over = {
        "id": "over_cap_0",
        "transcript": "চার",
        "expected": "rejected_over_cap",
        "duration_s": 30.0,
    }
    (root / "over_cap" / "manifest.jsonl").write_text(json.dumps(over, ensure_ascii=False))


def write_run(path: Path, lines: list[dict[str, object]]) -> None:
    path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines), encoding="utf-8")


def good_lines() -> list[dict[str, object]]:
    ids = ["a_000", "a_001", "over_cap_0"]
    return [RUN, *(clip(i, p) for p in ("raw", "filtered") for i in ids)]


def test_labels_come_from_every_manifest_under_the_root(tmp_path: Path) -> None:
    write_root(tmp_path)
    labels = load_labels(tmp_path)
    assert len(labels) == 3
    assert labels["over_cap_0"].domain == "over_cap"
    assert labels["a_000"].expected == "accepted"


def test_duplicate_label_id_is_rejected(tmp_path: Path) -> None:
    write_root(tmp_path)
    dup = {"id": "a_000", "transcript": "x", "expected": "accepted", "duration_s": 1.0}
    (tmp_path / "over_cap" / "manifest.jsonl").write_text(json.dumps(dup))
    with pytest.raises(ValueError, match="a_000"):
        load_labels(tmp_path)


def test_run_rows_load_against_labels(tmp_path: Path) -> None:
    write_root(tmp_path)
    write_run(tmp_path / "run.jsonl", good_lines())
    run, results = load_run(tmp_path / "run.jsonl", load_labels(tmp_path))
    assert run["threads"] == 6
    assert len(results) == 6


def test_run_line_may_record_versions_vad_and_caps(tmp_path: Path) -> None:
    write_root(tmp_path)
    extra = {
        "versions": {"faster_whisper": "1.2.1", "ctranslate2": "4.9.2", "ffmpeg": "ffmpeg 6.1"},
        "vad": {"threshold": 0.5},
        "caps": {"max_audio_s": 10, "max_audio_bytes": 2_000_000},
    }
    write_run(tmp_path / "run.jsonl", [RUN | extra, *good_lines()[1:]])
    run, results = load_run(tmp_path / "run.jsonl", load_labels(tmp_path))
    assert run["caps"] == extra["caps"]
    assert len(results) == 6


def _bad_first() -> list[dict[str, object]]:
    return [clip("a_000", "raw")]


def _unknown_key() -> list[dict[str, object]]:
    return [RUN, clip("a_000", "raw", extra=1)]


def _unknown_id() -> list[dict[str, object]]:
    return [RUN, clip("zzz", "raw")]


def _duplicate() -> list[dict[str, object]]:
    return [RUN, clip("a_000", "raw"), clip("a_000", "raw")]


def _missing() -> list[dict[str, object]]:
    return good_lines()[:-1]


@pytest.mark.parametrize(
    ("lines", "needle"),
    [
        (_bad_first(), "line 1"),
        (_unknown_key(), "line 2"),
        (_unknown_id(), "line 2"),
        (_duplicate(), "line 3"),
        (_missing(), "over_cap_0"),
    ],
)
def test_bad_run_files_name_the_line(
    tmp_path: Path, lines: list[dict[str, object]], needle: str
) -> None:
    write_root(tmp_path)
    write_run(tmp_path / "run.jsonl", lines)
    with pytest.raises(ValueError, match=needle):
        load_run(tmp_path / "run.jsonl", load_labels(tmp_path))


@pytest.mark.parametrize(
    "over",
    [
        {"text": None},
        {"text": ""},
        {"outcome": "rejected", "reason": "too_long"},
        {"decode_s": "1.0"},
        {"audio_s": True},
        {"outcome": "no_speech", "text": "x", "confidence": None},
        {"outcome": "no_speech", "text": "", "confidence": 0.5},
        {"reason": "too_long"},
        {"outcome": "no_speech", "text": "", "confidence": None, "reason": "unreadable"},
        {"outcome": "rejected", "reason": "weird", "text": None, "confidence": None,
         "avg_logprob": None, "no_speech_prob": None, "audio_s": None, "speech_s": None,
         "decode_s": None},
    ],
)  # fmt: skip
def test_clip_rows_must_follow_the_run_file_contract(
    tmp_path: Path, over: dict[str, object]
) -> None:
    write_root(tmp_path)
    write_run(tmp_path / "run.jsonl", [RUN, clip("a_000", "raw", **over)])
    with pytest.raises(ValueError, match="line 2"):
        load_run(tmp_path / "run.jsonl", load_labels(tmp_path))

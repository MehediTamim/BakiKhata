"""The clip transcriber against a scripted model and real ffmpeg: manifests in, run file out.
No real Whisper model is loaded here."""

import json
from importlib import metadata
from pathlib import Path

import numpy as np
import pytest
from eval.speech_rows import load_labels, load_run

from bakikhata.infrastructure.speech.audio_prep import AudioLimits, AudioPrep, find_ffmpeg
from bakikhata.infrastructure.speech.whisper import VAD_PARAMETERS, WhisperSpeech
from bakikhata.interface.transcribe_clips import (
    PIPELINES,
    RunPlan,
    clip_rows,
    read_clips,
    run_line,
    write_run,
)
from tests.infrastructure.speech.clips import tone_wav
from tests.infrastructure.speech.scripted_model import ScriptedModel, Seg

CLIP_KEYS = {
    "kind", "id", "pipeline", "outcome", "reason", "text", "avg_logprob",
    "no_speech_prob", "confidence", "audio_s", "speech_s", "decode_s", "prep_s",
}  # fmt: skip


def _manifest(path: Path, entries: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = (json.dumps({"id": i, "file": f, "transcript": "ref"}) for i, f in entries.items())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for name, seconds in (("audio/a.wav", 1.0), ("audio/b.wav", 10.5), ("sub/c.wav", 1.0)):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(tone_wav(seconds))
    _manifest(tmp_path / "manifest.jsonl", {"a": "audio/a.wav", "b": "audio/b.wav"})
    _manifest(tmp_path / "sub" / "manifest.jsonl", {"c": "sub/c.wav"})
    return tmp_path


def _speech(model: ScriptedModel) -> tuple[WhisperSpeech, AudioPrep]:
    prep = AudioPrep(find_ffmpeg(), AudioLimits(10, 2_000_000))
    return WhisperSpeech(model, prep), prep


def test_manifest_paths_resolve_against_the_root(root: Path) -> None:
    clips = read_clips(root)
    assert [c.id for c in clips] == ["a", "b", "c"]
    assert all(c.path.is_file() for c in clips)


def test_each_clip_runs_through_both_pipelines(root: Path) -> None:
    model = ScriptedModel([Seg("x")])
    speech, prep = _speech(model)
    rows = list(clip_rows(read_clips(root)[:1], speech, prep))
    assert [r["pipeline"] for r in rows] == list(PIPELINES)
    assert [c[1]["vad_filter"] for c in model.calls] == [False, True]
    assert rows[0]["outcome"] == "heard"


def test_over_cap_clip_is_a_rejected_row_and_never_reaches_the_model(root: Path) -> None:
    model = ScriptedModel([Seg("x")])
    speech, prep = _speech(model)
    rows = [r for r in clip_rows(read_clips(root), speech, prep) if r["id"] == "b"]
    assert len(rows) == 2
    assert all(r["outcome"] == "rejected" and r["reason"] == "too_long" for r in rows)
    assert all(r["text"] is None and r["decode_s"] is None for r in rows)
    assert len(model.calls) == 4  # a and c, two pipelines each


def test_no_speech_row_has_empty_text_and_no_confidence(root: Path) -> None:
    speech, prep = _speech(ScriptedModel([]))
    row = next(iter(clip_rows(read_clips(root)[:1], speech, prep)))
    assert (row["outcome"], row["text"], row["confidence"]) == ("no_speech", "", None)
    assert row["decode_s"] is not None


def test_write_run_starts_with_the_run_line_and_loads_in_the_scorer_schema(
    root: Path, tmp_path: Path
) -> None:
    speech, prep = _speech(ScriptedModel([Seg("x")]))
    out = tmp_path / "runs" / "run.jsonl"
    count = write_run(out, RunPlan(tuple(read_clips(root)), "model-dir"), speech, prep)
    lines = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert count == 6 and len(lines) == 7
    assert lines[0]["kind"] == "run" and lines[0]["model"] == "model-dir"
    assert lines[0]["pipelines"] == {
        "raw": {"filters": False, "vad": False},
        "filtered": {"filters": True, "vad": True},
    }
    assert all(line.keys() == CLIP_KEYS for line in lines[1:])
    assert lines[0]["vad"] == dict(VAD_PARAMETERS)
    assert lines[0]["caps"] == {"max_audio_s": 10, "max_audio_bytes": 2_000_000}
    versions = lines[0]["versions"]
    assert versions.keys() == {"faster_whisper", "ctranslate2", "ffmpeg"}
    assert versions["ffmpeg"].startswith("ffmpeg version ")


def test_two_untimed_warm_ups_on_silence_write_no_row(root: Path, tmp_path: Path) -> None:
    model = ScriptedModel([Seg("x")])
    speech, prep = _speech(model)
    count = write_run(tmp_path / "run.jsonl", RunPlan(tuple(read_clips(root)), "m"), speech, prep)
    warm_ups = model.calls[:2]
    assert all(np.array_equal(audio, np.zeros(16_000, np.float32)) for audio, _ in warm_ups)
    assert [options["vad_filter"] for _, options in warm_ups] == [False, True]
    assert len(model.calls) == 2 + 4  # two warm-ups, then a and c in two pipelines
    assert count == 6


def test_a_missing_package_is_recorded_not_fatal(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(name: str) -> str:
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, "version", missing)
    versions = run_line(RunPlan((), "m"), _speech(ScriptedModel())[1])["versions"]
    assert isinstance(versions, dict)
    assert versions["faster_whisper"] == versions["ctranslate2"] == "not installed"


def test_text_without_tokens_names_the_clip(root: Path) -> None:
    speech, prep = _speech(ScriptedModel([Seg("x", tokens=())]))
    with pytest.raises(ValueError, match="clip a"):
        list(clip_rows(read_clips(root)[:1], speech, prep))


def _labelled_root(root: Path) -> None:
    rows = [("a", "a.wav", 1.0, "d"), ("b", "b.wav", 1.0, "d"), ("c", "over/c.wav", 10.5, None)]
    for cid, file, seconds, domain in rows:
        (root / file).parent.mkdir(parents=True, exist_ok=True)
        (root / file).write_bytes(tone_wav(seconds))
        expected = "accepted" if domain else "rejected_over_cap"
        label = {"id": cid, "file": file, "transcript": "x", "duration_s": seconds}
        label["expected"] = expected
        if domain:  # an over-cap clip has no domain, as in the real manifests
            label["domain"] = domain
        folder = root / Path(file).parent
        with (folder / "manifest.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(label) + "\n")


@pytest.mark.parametrize(
    ("segments", "heard"),
    [([Seg("x")], "heard"), ([], "no_speech"), ([Seg("  ")], "no_speech")],
    ids=["one-segment", "no-segments", "whitespace-only"],
)
def test_run_file_loads_in_the_scorer(tmp_path: Path, segments: list[Seg], heard: str) -> None:
    _labelled_root(tmp_path)
    speech, prep = _speech(ScriptedModel(segments))
    run_file = tmp_path / "run.jsonl"
    write_run(run_file, RunPlan(tuple(read_clips(tmp_path)), "m"), speech, prep)
    _, results = load_run(run_file, load_labels(tmp_path))
    assert len(results) == 6
    by_id = {(r.id, r.pipeline): r for r in results}
    for pipeline in PIPELINES:
        assert (by_id["c", pipeline].outcome, by_id["c", pipeline].reason) == (
            "rejected",
            "too_long",
        )
        assert {by_id[cid, pipeline].outcome for cid in "ab"} == {heard}

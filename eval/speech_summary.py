"""Per-pipeline scoring of a speech run against the BanSpeech labels.
A silent or rejected speech clip counts its whole reference as errors."""

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from eval.speech_metrics import NumeralForm, char_errors, numeral_form, word_errors
from eval.speech_rows import ClipLabel, ClipResult

# Reference sentences that contain number words, read from the manifest.
NUMBER_CLIPS: Final = (
    "audio_books_000", "biography_003", "class_lecture_000", "sports_002",
    "sports_004", "television_news_002", "television_news_004",
)  # fmt: skip
ACCEPTED: Final = "accepted"


@dataclass(frozen=True, slots=True)
class PipelineSummary:
    pipeline: str
    speech_clips: int
    heard: int
    no_speech: int
    word_edits: int
    ref_words: int
    char_edits: int
    ref_chars: int
    exact: int
    right_rejects: int
    expected_rejects: int
    false_rejects: int
    p50_s: float
    p95_s: float
    max_s: float
    realtime_factor: float
    digits_in_hypotheses: int


def percentile(values: Sequence[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def speech_pairs(
    labels: Mapping[str, ClipLabel], results: Sequence[ClipResult], pipeline: str
) -> Iterator[tuple[ClipLabel, ClipResult]]:
    for r in results:
        if r.pipeline == pipeline and labels[r.id].expected == ACCEPTED:
            yield labels[r.id], r


def clip_errors(label: ClipLabel, result: ClipResult) -> tuple[tuple[int, int], tuple[int, int]]:
    heard = result.text if result.outcome == "heard" and result.text else ""
    return word_errors(label.transcript, heard), char_errors(label.transcript, heard)


def exact_by_clip(
    labels: Mapping[str, ClipLabel], results: Sequence[ClipResult], pipeline: str
) -> dict[str, bool]:
    return {
        lab.id: res.outcome == "heard" and clip_errors(lab, res)[0][0] == 0
        for lab, res in speech_pairs(labels, results, pipeline)
    }


def _timing(results: Sequence[ClipResult]) -> tuple[float, float, float, float]:
    timed = [(r.prep_s + r.decode_s) for r in results if r.decode_s is not None]
    heard = [r for r in results if r.outcome == "heard" and r.audio_s and r.decode_s is not None]
    audio = sum(r.audio_s or 0.0 for r in heard)
    spent = sum(r.prep_s + (r.decode_s or 0.0) for r in heard)
    return (
        percentile(timed, 0.5),
        percentile(timed, 0.95),
        max(timed, default=0.0),
        (spent / audio if audio else 0.0),
    )


def summarize(
    labels: Mapping[str, ClipLabel], results: Sequence[ClipResult], pipeline: str
) -> PipelineSummary:
    mine = [r for r in results if r.pipeline == pipeline]
    pairs = list(speech_pairs(labels, results, pipeline))
    errors = [clip_errors(lab, res) for lab, res in pairs]
    refused = [r for r in mine if labels[r.id].expected != ACCEPTED]
    p50, p95, longest, rtf = _timing(mine)
    return PipelineSummary(
        pipeline=pipeline,
        speech_clips=len(pairs),
        heard=sum(res.outcome == "heard" for _, res in pairs),
        no_speech=sum(res.outcome == "no_speech" for _, res in pairs),
        word_edits=sum(w[0] for w, _ in errors),
        ref_words=sum(w[1] for w, _ in errors),
        char_edits=sum(c[0] for _, c in errors),
        ref_chars=sum(c[1] for _, c in errors),
        exact=sum(
            res.outcome == "heard" and w[0] == 0
            for (_, res), (w, _) in zip(pairs, errors, strict=True)
        ),
        right_rejects=sum(r.outcome == "rejected" and r.reason == "too_long" for r in refused),
        expected_rejects=len(refused),
        false_rejects=sum(res.outcome == "rejected" for _, res in pairs),
        p50_s=p50,
        p95_s=p95,
        max_s=longest,
        realtime_factor=rtf,
        digits_in_hypotheses=sum(
            res.outcome == "heard" and numeral_form(res.text or "") is not NumeralForm.NO_DIGITS
            for _, res in pairs
        ),
    )

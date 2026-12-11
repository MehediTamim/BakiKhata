"""Ports the application needs from the outside world: khata store, clock, speech, model, tracer.
Adapters live in infrastructure; tests use the fakes in tests/fakes."""

import math
from collections.abc import Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Protocol

from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.khata.entry import Line
from bakikhata.domain.khata.khata import Khata


@dataclass(frozen=True, slots=True)
class LoadedKhata:
    """The khata as read from storage, with the byte count of any torn tail moved aside."""

    khata: Khata
    torn_tail_bytes: int


class KhataStore(Protocol):
    def load(self) -> LoadedKhata:
        """Read every line; KhataCorrupted on a bad row or chain, KhataReadFailed on OS errors."""
        ...

    def append(self, lines: tuple[Line, ...]) -> None:
        """Write all lines or none; an empty tuple is a no-op.

        Raises KhataConflict when lines[0] does not chain onto the stored tail, KhataWriteFailed
        when nothing reached the disk, and KhataCorrupted from the first load if none ran yet.
        """
        ...


class Clock(Protocol):
    def now(self) -> datetime:
        """An aware datetime in the shop's zone."""
        ...


@dataclass(frozen=True, slots=True)
class Transcript:
    """What Whisper heard: non-blank text and a confidence in [0, 1]."""

    text: str
    confidence: float

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError("transcript text is blank")
        if not math.isfinite(self.confidence) or not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence outside [0, 1]: {self.confidence}")


@dataclass(frozen=True, slots=True)
class NoSpeech:
    """VAD or Whisper found nothing to write down; the shopkeeper is asked to repeat."""


class SpeechToText(Protocol):
    def transcribe(self, audio: bytes) -> Transcript | NoSpeech:
        """Raises AudioRejected (too large, too long, unreadable) and SpeechUnavailable."""
        ...


class Attempt(Enum):
    FIRST = "first"
    RETRY = "retry"  # the adapter sends a changed prompt


class IntentModel(Protocol):
    def read_intent(self, text: str, attempt: Attempt) -> IntentProposal:
        """Classify one normalized message; customer_text is copied from it or empty.

        Raises ModelUnavailable (down, HTTP 5xx, runner killed, breaker open), ModelTimedOut
        (no reply within Settings.llm_timeout_s) and ModelReplyInvalid (not JSON, an intent
        outside the enum, a missing field). Never returns a partial proposal.
        """
        ...


TraceValue = str | int | float | bool | None


@dataclass(frozen=True, slots=True)
class SpanRecord:
    """One timed stage of a request: its name, wall milliseconds and noted fields."""

    name: str
    ms: float
    fields: Mapping[str, TraceValue]


@dataclass(frozen=True, slots=True)
class TraceRecord:
    """Everything one request left behind: one JSON line in traces.jsonl."""

    trace_id: str
    kind: str
    started_at: datetime
    total_ms: float
    fields: Mapping[str, TraceValue]
    spans: tuple[SpanRecord, ...]


class Span(Protocol):
    def note(self, **fields: TraceValue) -> None:
        """Add fields; a later value for the same key replaces the earlier one."""
        ...


class Tracer(Protocol):
    def request(self, kind: str) -> AbstractContextManager[Span]:
        """One record per request; spans opened inside join it. On exit the record is finished
        once, also when the block raises (field "error" = the exception's class name; the
        exception propagates). A request inside an open request raises RuntimeError."""
        ...

    def span(self, name: str) -> AbstractContextManager[Span]:
        """Time one stage of the open request. Outside a request the span becomes its own
        one-span record of kind `name`. A raised exception is noted as "error" and re-raised."""
        ...

    def last(self) -> TraceRecord | None:
        """The most recently finished record (the UI "why" panel)."""
        ...


@dataclass(frozen=True, slots=True)
class Neighbour:
    """One train example close to a message: its label and its cosine similarity."""

    case_id: str
    group_id: str
    intent: Intent
    message: str  # the normalized train sentence
    answer: str  # the example's JSON answer, as a prompt shows it
    similarity: float


class ExampleIndex(Protocol):
    def nearest(self, text: str, k: int) -> tuple[Neighbour, ...]:
        """The k examples most similar to one normalized message, most similar first (ties by
        case_id). Raises ModelUnavailable or ModelTimedOut when the message cannot be embedded."""
        ...

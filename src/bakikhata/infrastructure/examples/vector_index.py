"""The example bank rows and a cosine index over their bge-m3 vectors.
The index answers `nearest` for one message; it never decides an intent."""

import json
import math
from dataclasses import dataclass
from pathlib import Path

from bakikhata.application.errors import ModelReplyInvalid
from bakikhata.application.ports import Neighbour, Tracer
from bakikhata.domain.conversation.intent import Intent
from bakikhata.infrastructure.ollama.embedder import Embedder
from bakikhata.infrastructure.ollama.intent_reply import parse_reply

_FIELDS = ("case_id", "group_id", "intent", "message", "answer")


@dataclass(frozen=True, slots=True)
class BankRow:
    case_id: str
    group_id: str
    intent: Intent
    message: str  # normalized
    answer: str  # JSON, accepted by parse_reply


def _row(line: str) -> BankRow:
    data = json.loads(line)
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) for k in _FIELDS):
        raise ValueError("not an object of five strings")
    if not data["message"] or not data["case_id"]:
        raise ValueError("empty message or id")
    try:
        parse_reply(data["answer"])
    except ModelReplyInvalid as exc:
        raise ValueError("answer breaks the reply schema") from exc
    return BankRow(
        data["case_id"], data["group_id"], Intent(data["intent"]), data["message"], data["answer"]
    )


def load_bank(path: Path) -> tuple[BankRow, ...]:
    rows: list[BankRow] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(_row(line))
        except ValueError as exc:  # JSONDecodeError and a bad Intent value are ValueErrors
            raise ValueError(f"example bank line {number}: {exc}") from exc
    return tuple(rows)


def _unit(vector: tuple[float, ...]) -> tuple[float, ...]:
    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0.0:
        raise ValueError("zero vector")
    return tuple(v / norm for v in vector)


class VectorIndex:
    def __init__(
        self,
        rows: tuple[BankRow, ...],
        vectors: tuple[tuple[float, ...], ...],
        query: Embedder,
        tracer: Tracer,
    ) -> None:
        if len(rows) != len(vectors):
            raise ValueError("one vector per bank rows is required")
        self._rows = rows
        self._vectors = tuple(_unit(v) for v in vectors)
        self._query = query
        self._tracer = tracer

    def excluding(self, group_id: str) -> "VectorIndex":
        kept = [i for i, r in enumerate(self._rows) if r.group_id != group_id]
        return VectorIndex(
            tuple(self._rows[i] for i in kept),
            tuple(self._vectors[i] for i in kept),
            self._query,
            self._tracer,
        )

    def nearest(self, text: str, k: int) -> tuple[Neighbour, ...]:
        if k < 1:
            raise ValueError("k must be at least 1")
        with self._tracer.span("embed") as span:
            reply = self._query.embed(text)
            span.note(model_ms=reply.model_ms, cached=reply.cached)
        query = _unit(reply.vector)
        scored = [
            (sum(a * b for a, b in zip(query, vector, strict=True)), row)
            for row, vector in zip(self._rows, self._vectors, strict=True)
        ]
        scored.sort(key=lambda pair: (-pair[0], pair[1].case_id))
        return tuple(
            Neighbour(r.case_id, r.group_id, r.intent, r.message, r.answer, s)
            for s, r in scored[:k]
        )


def build_index(
    rows: tuple[BankRow, ...], bank: Embedder, query: Embedder, tracer: Tracer
) -> VectorIndex:
    vectors = tuple(bank.embed(r.message).vector for r in rows)
    return VectorIndex(rows, vectors, query, tracer)

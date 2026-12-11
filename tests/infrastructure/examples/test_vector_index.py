"""Tests for the bank loader and the cosine index, with a scripted embedder and no Ollama.
The index is checked for order, group exclusion, trace notes and error pass-through."""

import json
from pathlib import Path

import pytest

from bakikhata.application.errors import ModelTimedOut
from bakikhata.application.ports import ExampleIndex
from bakikhata.domain.conversation.intent import Intent
from bakikhata.infrastructure.examples.vector_index import (
    BankRow,
    VectorIndex,
    build_index,
    load_bank,
)
from bakikhata.infrastructure.ollama.client import EmbedReply
from tests.fakes.tracer import RecordingTracer

ANSWER = json.dumps({"intent": "balance", "customer_text": "", "amount_text": ""})


def row(case_id: str, group: str = "g1") -> BankRow:
    return BankRow(case_id, group, Intent.BALANCE, f"m-{case_id}", ANSWER)


class FakeEmbedder:
    def __init__(self, vectors: dict[str, tuple[float, ...]], cached: bool = False) -> None:
        self._vectors = vectors
        self._cached = cached
        self.calls: list[str] = []

    def embed(self, text: str) -> EmbedReply:
        self.calls.append(text)
        return EmbedReply(self._vectors[text], 7.0, self._cached)


class Failing:
    def embed(self, text: str) -> EmbedReply:
        raise ModelTimedOut("slow")


def index(
    rows: tuple[BankRow, ...], vectors: tuple[tuple[float, ...], ...], query: FakeEmbedder
) -> VectorIndex:
    return VectorIndex(rows, vectors, query, RecordingTracer())


def test_nearest_orders_by_cosine_then_id() -> None:
    rows = (row("tr-0003"), row("tr-0001"), row("tr-0002"))
    vectors = ((1.0, 0.0), (1.0, 0.0), (0.0, 1.0))
    found = index(rows, vectors, FakeEmbedder({"q": (2.0, 0.0)})).nearest("q", 3)
    assert [n.case_id for n in found] == ["tr-0001", "tr-0003", "tr-0002"]
    assert [round(n.similarity, 3) for n in found] == [1.0, 1.0, 0.0]
    assert found[0].message == "m-tr-0001" and found[0].intent is Intent.BALANCE


def test_nearest_keeps_only_k_and_refuses_k_below_one() -> None:
    idx = index((row("a"), row("b")), ((1.0, 0.0), (0.0, 1.0)), FakeEmbedder({"q": (1.0, 0.0)}))
    assert len(idx.nearest("q", 1)) == 1
    with pytest.raises(ValueError, match="k"):
        idx.nearest("q", 0)


def test_excluding_drops_a_group_without_embedding_again() -> None:
    query = FakeEmbedder({"q": (1.0, 0.0)})
    rows = (row("a", "g1"), row("b", "g2"))
    narrowed = index(rows, ((1.0, 0.0), (0.0, 1.0)), query).excluding("g1")
    assert [n.case_id for n in narrowed.nearest("q", 5)] == ["b"]
    assert query.calls == ["q"]


def test_query_span_notes_model_time_and_cache() -> None:
    tracer = RecordingTracer()
    query = FakeEmbedder({"q": (1.0, 0.0)}, cached=True)
    VectorIndex((row("a"),), ((1.0, 0.0),), query, tracer).nearest("q", 1)
    record = tracer.last()
    assert record is not None and record.spans[0].name == "embed"
    assert dict(record.spans[0].fields) == {"model_ms": 7.0, "cached": True}


def test_embedding_errors_pass_through() -> None:
    idx = VectorIndex((row("a"),), ((1.0, 0.0),), Failing(), RecordingTracer())
    with pytest.raises(ModelTimedOut):
        idx.nearest("q", 1)


def test_build_index_embeds_each_row_once_with_the_bank_embedder() -> None:
    bank = FakeEmbedder({"m-a": (1.0, 0.0), "m-b": (0.0, 1.0)})
    built = build_index(
        (row("a"), row("b")), bank, FakeEmbedder({"q": (0.0, 1.0)}), RecordingTracer()
    )
    assert bank.calls == ["m-a", "m-b"]
    assert built.nearest("q", 1)[0].case_id == "b"


def test_vectors_must_match_rows_and_not_be_zero() -> None:
    with pytest.raises(ValueError, match="rows"):
        index((row("a"),), (), FakeEmbedder({}))
    with pytest.raises(ValueError, match="zero"):
        index((row("a"),), ((0.0, 0.0),), FakeEmbedder({}))


def bank_line(**over: str) -> str:
    base = {
        "case_id": "tr-1",
        "group_id": "g",
        "intent": "balance",
        "message": "m",
        "answer": ANSWER,
    }
    return json.dumps(base | over, ensure_ascii=False)


@pytest.mark.parametrize(
    ("lines", "number"),
    [
        (["not json"], 1),
        ([bank_line(), json.dumps([1])], 2),
        ([bank_line(intent="nope")], 1),
        ([bank_line(), bank_line(answer='{"intent": "x"}')], 2),
        ([bank_line(), "", bank_line(message="")], 3),
    ],
    ids=["bad-json", "not-object", "bad-intent", "bad-answer", "empty-message"],
)
def test_load_bank_names_bad_lines(tmp_path: Path, lines: list[str], number: int) -> None:
    path = tmp_path / "bank.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=f"line {number}"):
        load_bank(path)


def test_load_bank_reads_rows(tmp_path: Path) -> None:
    path = tmp_path / "bank.jsonl"
    path.write_text(bank_line() + "\n", encoding="utf-8")
    assert load_bank(path) == (BankRow("tr-1", "g", Intent.BALANCE, "m", ANSWER),)


def test_index_is_an_example_index() -> None:
    idx: ExampleIndex = index((row("a"),), ((1.0, 0.0),), FakeEmbedder({}))
    assert idx is not None

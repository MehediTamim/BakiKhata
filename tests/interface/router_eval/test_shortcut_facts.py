"""Experiment B facts: leave-one-group-out neighbours, the gate's mirror of the rule, replay-only.
Vectors are two-dimensional fakes keyed by text; no model and no Ollama anywhere."""

import json
from pathlib import Path

import pytest
from eval.schema import Case, Expectation, Turn
from eval.shortcut_gate import answer, load_facts

from bakikhata.application.intent.shortcut import features, shortcut_intent
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.settings import RouterSettings
from bakikhata.infrastructure.examples.vector_index import BankRow, VectorIndex, build_index
from bakikhata.infrastructure.ollama.client import EmbedReply
from bakikhata.infrastructure.ollama.embedder import EmbedOptions
from bakikhata.infrastructure.ollama.vector_cache import VectorCache, vector_key
from bakikhata.interface.router_eval.bank import write_bank
from bakikhata.interface.router_eval.experiments import main
from bakikhata.interface.router_eval.shortcut_facts import fact_row, write_facts
from tests.fakes.tracer import RecordingTracer
from tests.interface.router_eval.cases_dir import VALID, make_cases

SAY = "করিম ভাই ৫০০ টাকার বাকি নিল"
QUERY = normalize(SAY)
VECTORS = {
    "a1": (1.0, 0.0), "b1": (0.8, 0.6), "c1": (0.0, 1.0), "b2": (0.6, 0.8), QUERY: (0.9, 0.44),
}  # fmt: skip
EXPECT = Expectation("do", "add_credit", 500, "c01", None, None)


class FakeEmbedder:
    def embed(self, text: str) -> EmbedReply:
        return EmbedReply(VECTORS[text], 0.0, True)


def case(group: str, case_id: str = "tr-0001") -> Case:
    return Case(case_id, (Turn(SAY, 0, EXPECT),), "bangla", frozenset(), group, "blind", None)


def index() -> VectorIndex:
    def row(name: str, group: str, intent: Intent) -> BankRow:
        return BankRow(name, group, intent, name, "{}")

    rows = (
        row("a1", "ga", Intent.ADD_CREDIT),
        row("b1", "gb", Intent.ADD_PAYMENT),
        row("c1", "gc", Intent.BALANCE),
        row("b2", "gb", Intent.BALANCE),
    )
    return build_index(rows, FakeEmbedder(), FakeEmbedder(), RecordingTracer())


def test_own_group_is_never_a_neighbour() -> None:
    settings = RouterSettings(neighbours=20)
    # the query sits near b1 and b2; with group gb left out, a1 (entry) is the nearest left
    row = fact_row(case("gb"), index(), settings)
    assert row["label"] == "entry"
    assert row["top1"] == pytest.approx(0.9 / (0.81 + 0.44**2) ** 0.5, abs=1e-5)
    # with group ga left out, b1 (0.8, 0.6) is nearest and the best other label is b2's balance
    other = fact_row(case("ga"), index(), settings)
    assert other["top1"] == pytest.approx(0.984 / (0.81 + 0.44**2) ** 0.5, abs=1e-5)
    assert other["margin"] == pytest.approx(0.092 / (0.81 + 0.44**2) ** 0.5, abs=1e-5)


def test_gate_mirrors_the_application_rule(tmp_path: Path) -> None:
    rows = [
        fact_row(case(g, f"tr-{n}"), index(), RouterSettings())
        for n, g in enumerate(["ga", "gb", "gc"])
    ]
    write_facts(rows, tmp_path)
    for fact, group in zip(load_facts(tmp_path / "facts.jsonl"), ("ga", "gb", "gc"), strict=True):
        found = features(index().excluding(group).nearest(QUERY, RouterSettings().neighbours))
        for top1, margin in ((0.5, 0.0), (0.9, 0.05), (0.99, 0.0)):
            rule = shortcut_intent(found, QUERY, RouterSettings(top1, margin)) if found else None
            assert answer(fact, top1, margin) == (rule.value if rule else None)


def test_facts_file_is_stable_and_holds_no_text(tmp_path: Path) -> None:
    rows = [
        fact_row(case(g, f"tr-{n}"), index(), RouterSettings()) for n, g in ((2, "ga"), (1, "gb"))
    ]
    write_facts(rows, tmp_path / "one")
    write_facts(rows[::-1], tmp_path / "two")
    one = (tmp_path / "one" / "facts.jsonl").read_text(encoding="utf-8")
    assert one == (tmp_path / "two" / "facts.jsonl").read_text(encoding="utf-8")
    assert [json.loads(x)["case_id"] for x in one.splitlines()] == ["tr-1", "tr-2"]
    assert SAY not in one and QUERY not in one and "করিম" not in one
    assert set(json.loads(one.splitlines()[0])) == {
        "case_id", "group_id", "gold_intent", "gold_ask_for", "label", "top1", "margin", "lexicon",
    }  # fmt: skip


def vectors_file(tmp_path: Path, texts: dict[str, tuple[float, ...]]) -> Path:
    options = EmbedOptions()
    path = tmp_path / "vectors.jsonl"
    cache = VectorCache(path, options.model, "sha256:test")
    for text, vector in texts.items():
        cache.put(vector_key(options.model, "sha256:test", text), EmbedReply(vector, 1.0))
    return path


def setup_run(tmp_path: Path, vectors: dict[str, tuple[float, ...]]) -> list[str]:
    cases = make_cases(tmp_path / "cases", "train", [[SAY]])
    bank = tmp_path / "bank.jsonl"
    write_bank([BankRow("tr-0900", "g2", Intent.ADD_CREDIT, "x1", VALID)], bank)
    return ["facts", "--bank", str(bank), "--vectors", str(vectors_file(tmp_path, vectors)),
            "--out", str(tmp_path / "out"), "--cases", str(cases)]  # fmt: skip


def test_facts_command_replays_the_vector_cache(tmp_path: Path) -> None:
    assert main(setup_run(tmp_path, {"x1": (1.0, 0.0), QUERY: (0.9, 0.44)})) == 0
    facts = load_facts(tmp_path / "out" / "facts.jsonl")
    assert [(f.case_id, f.label, f.lexicon) for f in facts] == [("tr-0001", "entry", "credit")]
    assert json.loads((tmp_path / "out" / "run.json").read_text(encoding="utf-8")) == {
        "bank_size": 1
    }


def test_a_vector_miss_exits_2_and_says_how_to_fix_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(setup_run(tmp_path, {"x1": (1.0, 0.0)})) == 2
    assert "run make router-embed first" in capsys.readouterr().err
    assert not (tmp_path / "out" / "facts.jsonl").exists()

"""Experiment B facts: for each train sentence, the nearest examples from the other writer groups.
Replay-only: every vector comes from the committed cache, so no model runs here."""

import json
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

from eval.load import load_cases
from eval.schema import Case

from bakikhata.application.intent.shortcut import features
from bakikhata.application.ports import Span, TraceRecord
from bakikhata.domain.language.direction import read_direction
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.settings import RouterSettings, Settings
from bakikhata.infrastructure.examples.vector_index import VectorIndex, build_index, load_bank
from bakikhata.infrastructure.ollama.embedder import EmbedOptions
from bakikhata.infrastructure.ollama.response_cache import CacheMiss
from bakikhata.infrastructure.ollama.vector_cache import CachedEmbedder, VectorCache

_DIGITS = 6


class _Note:
    def note(self, **fields: object) -> None:
        """A facts run keeps no trace."""


class _SilentTracer:
    @contextmanager
    def request(self, kind: str) -> Iterator[Span]:
        yield _Note()

    @contextmanager
    def span(self, name: str) -> Iterator[Span]:
        yield _Note()

    def last(self) -> TraceRecord | None:
        return None


def fact_row(case: Case, index: VectorIndex, settings: RouterSettings) -> dict[str, object]:
    turn = case.turns[0]
    if turn.expect is None:
        raise ValueError(f"{case.id} has no label")
    text = normalize(turn.say)
    found = features(index.excluding(case.group_id).nearest(text, settings.neighbours))
    direction = read_direction(text).direction
    return {
        "case_id": case.id,
        "group_id": case.group_id,
        "gold_intent": turn.expect.intent,
        "gold_ask_for": turn.expect.ask_for,
        "label": found.label if found else "",  # no neighbour outside the group: never answers
        "top1": round(found.top1, _DIGITS) if found else 0.0,
        "margin": round(found.margin, _DIGITS) if found else 0.0,
        "lexicon": direction.value if direction else None,
    }


def write_facts(rows: Sequence[Mapping[str, object]], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    ordered = sorted(rows, key=lambda r: str(r["case_id"]))
    lines = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered)
    (out / "facts.jsonl").write_text(lines, encoding="utf-8")


def _digest(vectors: Path) -> str:
    """The model digest the cache was recorded with; replay needs no Ollama to learn it."""
    with vectors.open(encoding="utf-8") as handle:
        header = json.loads(handle.readline())
    digest = header.get("digest") if isinstance(header, dict) else None
    if not isinstance(digest, str):
        raise CacheMiss("vector cache header")
    return digest


def run_facts(bank: Path, vectors: Path, cases_dir: Path, out: Path) -> int:
    """Writes facts.jsonl and run.json; a vector missing from the cache raises CacheMiss."""
    model = EmbedOptions().model
    digest = _digest(vectors)
    embedder = CachedEmbedder(VectorCache(vectors, model, digest), None, model, digest)
    rows = load_bank(bank)
    index = build_index(rows, embedder, embedder, _SilentTracer())
    cases = [c for c in load_cases(cases_dir / "train.jsonl") if _labelled(c)]
    router = Settings().router
    write_facts([fact_row(c, index, router) for c in cases], out)
    (out / "run.json").write_text(json.dumps({"bank_size": len(rows)}) + "\n", encoding="utf-8")
    return len(cases)


def _labelled(case: Case) -> bool:
    return len(case.turns) == 1 and case.turns[0].expect is not None

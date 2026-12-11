"""Experiment B commands: `bank` writes the example bank, `embed` caches bge-m3 vectors,
`facts` replays them. Only `embed` talks to a model: the bge-m3 tag, one lock-wrapped run."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

import httpx
from eval.load import load_cases, load_shop
from eval.schema import Case

from bakikhata.application.errors import ModelTimedOut, ModelUnavailable
from bakikhata.domain.language.normalize import normalize
from bakikhata.infrastructure.ollama.client import OllamaClient
from bakikhata.infrastructure.ollama.embedder import EmbedOptions, OllamaEmbedder
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.response_cache import CacheMiss, RunAborted
from bakikhata.infrastructure.ollama.vector_cache import CachedEmbedder, VectorCache
from bakikhata.interface.router_eval.bank import bank_row, write_bank
from bakikhata.interface.router_eval.shortcut_facts import run_facts


def _say(message: str) -> None:
    sys.stderr.write(message + "\n")


SPLITS = ("train", "heldout", "adversarial", "followups")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="experiments")
    sub = parser.add_subparsers(dest="command", required=True)
    bank = sub.add_parser("bank", help="write the example bank (no model)")
    bank.add_argument("--out", type=Path, required=True)
    bank.add_argument("--cases", type=Path, default=Path("eval/cases"))
    embed = sub.add_parser("embed", help="embed case sentences with bge-m3 (real model)")
    embed.add_argument("--splits", nargs="+", choices=SPLITS, required=True)
    embed.add_argument("--vectors", type=Path, required=True)
    embed.add_argument("--cases", type=Path, default=Path("eval/cases"))
    facts = sub.add_parser("facts", help="leave-one-group-out facts from cached vectors (no model)")
    facts.add_argument("--bank", type=Path, required=True)
    facts.add_argument("--vectors", type=Path, required=True)
    facts.add_argument("--out", type=Path, required=True)
    facts.add_argument("--cases", type=Path, default=Path("eval/cases"))
    return parser


def _run_bank(out: Path, cases_dir: Path) -> int:
    shop = load_shop(cases_dir / "shop.json")
    rows = [r for c in load_cases(cases_dir / "train.jsonl") if (r := bank_row(c, shop))]
    out.parent.mkdir(parents=True, exist_ok=True)
    write_bank(rows, out)
    _say(f"bank: {len(rows)} examples written")
    return 0


def _texts(cases: Sequence[Case]) -> list[str]:
    """Each labelled single-turn sentence once, normalized, in first-seen order."""
    said = (c.turns[0].say for c in cases if len(c.turns) == 1 and c.turns[0].expect is not None)
    return list(dict.fromkeys(normalize(s) for s in said))


def _run_embed(splits: Sequence[str], vectors: Path, cases_dir: Path, http: httpx.Client) -> int:
    options = EmbedOptions()
    client = OllamaClient(http)
    digest = client.digest(options.model)
    if digest is None:
        _say(f"{options.model} is not installed: run `ollama pull bge-m3`")
        return 2
    ollama = OllamaEmbedder(client, options)
    ollama.warm()
    embedder = CachedEmbedder(
        VectorCache(vectors, options.model, digest), ollama, options.model, digest
    )
    cases = [c for s in splits for c in load_cases(cases_dir / f"{s}.jsonl")]
    texts = _texts(cases)
    fresh = sum(not embedder.embed(t).cached for t in texts)
    _say(f"embedded {fresh} new texts ({len(texts)} in all)")
    return 0


def _run_facts(args: argparse.Namespace) -> int:
    try:
        count = run_facts(args.bank, args.vectors, args.cases, args.out)
    except (CacheMiss, OSError):  # a missing or short vector cache; this command never embeds
        _say("vectors missing: run make router-embed first")
        return 2
    except ValueError as exc:
        _say(f"facts stopped: {exc}")
        return 2
    _say(f"facts: {count} rows written")
    return 0


def main(argv: Sequence[str] | None = None, transport: httpx.BaseTransport | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "bank":
        return _run_bank(args.out, args.cases)
    if args.command == "facts":
        return _run_facts(args)
    http = httpx.Client(base_url=OllamaOptions().base_url, transport=transport)
    try:
        return _run_embed(args.splits, args.vectors, args.cases, http)
    except (ModelUnavailable, ModelTimedOut, RunAborted) as exc:
        _say(f"embed stopped: {exc}")
        return 1
    finally:
        http.close()


if __name__ == "__main__":
    sys.exit(main())

"""Command: python -m bakikhata.interface.ablation record|replay --out DIR.
Writes eval_probe, eval_turn and eval_answer traces and run.json; only record calls a model."""

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Final
from zoneinfo import ZoneInfo

import httpx
from eval.load import load_shop

from bakikhata.application.intent.cascade import Cascade
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.ollama.client import Chat, OllamaClient
from bakikhata.infrastructure.ollama.intent_model import OllamaIntentModel
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT, IntentPrompt, load_prompt
from bakikhata.infrastructure.ollama.response_cache import (
    CachedChat,
    ResponseCache,
    RunAborted,
    read_header,
)
from bakikhata.infrastructure.ollama.warm_up import NotReady, warm_up
from bakikhata.infrastructure.runtime.system_clock import SystemClock
from bakikhata.infrastructure.tracing.jsonl_tracer import JsonlTracer
from bakikhata.interface.ablation.recorder import Bench, CaseStopped, record_splits
from bakikhata.interface.router_eval.run_file import rules_sha256, write_run

_CACHE: Final = Path("eval/cache/llm-intent.jsonl")
_GATED: Final = ("heldout", "adversarial", "followups")
_CLOCK: Final = SystemClock(ZoneInfo(Settings().timezone))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ablation", description=__doc__)
    parser.add_argument("mode", choices=("record", "replay"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=_CACHE)
    parser.add_argument("--cases", type=Path, default=Path("eval/cases"))
    parser.add_argument("--splits", nargs="+", default=list(_GATED))
    parser.add_argument("--limit", type=int)
    parser.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT)
    parser.add_argument("--system", choices=("llm", "cascade"), default="llm")
    parser.add_argument("--no-probe", action="store_true")
    return parser


def _record_chat(
    cache: Path, options: OllamaOptions, prompt: IntentPrompt, out: Path
) -> tuple[Chat, str, str]:  # pragma: no cover (needs a running Ollama)
    client = OllamaClient(httpx.Client(base_url=options.base_url))
    digest = client.digest(options.model)
    if digest is None:
        raise RunAborted(f"ollama pull {options.model}")
    warm = JsonlTracer(out / "traces-warm-up.jsonl", _CLOCK)
    ready = warm_up(client, prompt, options, warm)
    if isinstance(ready, NotReady):
        raise RunAborted(ready.hint)
    return CachedChat(ResponseCache(cache, options.model, digest), client), options.model, digest


def _chat(
    args: argparse.Namespace, options: OllamaOptions, prompt: IntentPrompt
) -> tuple[Chat, str, str]:
    if args.mode == "record":  # pragma: no cover
        return _record_chat(args.cache, options, prompt, args.out)
    model, digest = read_header(args.cache)
    return CachedChat(ResponseCache(args.cache, model, digest), None), model, digest


def cache_lines(path: Path) -> int:
    """Lines in the cache file; 0 before the first record run creates it."""
    if not path.exists():
        return 0
    with path.open(encoding="utf-8") as handle:
        return sum(1 for _ in handle)


def _run(args: argparse.Namespace) -> dict[str, object]:
    options, prompt = OllamaOptions(), load_prompt(args.prompt)
    chat, model, digest = _chat(args, options, prompt)
    tracer = JsonlTracer(args.out / "traces.jsonl", _CLOCK)
    intent = OllamaIntentModel(chat, prompt, options, tracer)
    with tempfile.TemporaryDirectory() as work:
        shop = load_shop(args.cases / "shop.json")
        system = Cascade(intent, tracer) if args.system == "cascade" else None
        bench = Bench(intent, tracer, Settings(), shop, Path(work), system, not args.no_probe)
        counts = record_splits(args.cases, args.splits, args.limit, bench)
    run: dict[str, object] = {
        "splits": args.splits, "limit": args.limit, "model": model, "digest": digest,
        "prompt_sha256": prompt.sha256, "options": options.model_options(), "cases": counts,
        "system": args.system,
    }  # fmt: skip
    if args.system == "cascade":
        run["rules_sha256"] = rules_sha256()
    return run


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "traces.jsonl").unlink(missing_ok=True)
    before = cache_lines(args.cache)
    try:
        run = _run(args)
    except (CaseStopped, RunAborted, ValueError, OSError) as exc:
        sys.stderr.write(f"ablation: {exc}\n")
        return 2
    write_run(args.out, run)
    if args.mode == "record":  # pragma: no cover (needs a running Ollama)
        sys.stderr.write(f"recorded {cache_lines(args.cache) - before} new model replies\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Command: python -m bakikhata.interface.router_eval rules|record|replay.
Writes router_probe traces and run.json; record is the only mode that calls a model."""

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final
from zoneinfo import ZoneInfo

import httpx

from bakikhata.application.errors import ModelUnavailable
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
from bakikhata.interface.router_eval.probe import ProbeStopped, RouterBench, probe_splits
from bakikhata.interface.router_eval.run_file import rules_sha256, write_run

_CLOCK: Final = SystemClock(ZoneInfo("Asia/Dhaka"))
_CACHE: Final = Path("eval/cache/llm-intent.jsonl")
_GATED: Final = ("heldout", "adversarial")


class SetupFailed(Exception):  # noqa: N818 (a message for the operator, not a fault)
    """The record run cannot start; the message says what to do."""


# (options, prompt, warm-up tracer) -> (chat that reaches Ollama, model digest)
Connect = Callable[[OllamaOptions, IntentPrompt, JsonlTracer], tuple[Chat, str]]


def connect_ollama(
    options: OllamaOptions, prompt: IntentPrompt, tracer: JsonlTracer
) -> tuple[Chat, str]:
    client = OllamaClient(httpx.Client(base_url=options.base_url))
    try:
        digest = client.digest(options.model)
    except ModelUnavailable as exc:
        raise SetupFailed("ollama serve") from exc
    if digest is None:
        raise SetupFailed(f"ollama pull {options.model}")
    ready = warm_up(client, prompt, options, tracer)
    if isinstance(ready, NotReady):
        raise SetupFailed(ready.hint)
    return client, digest


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="router_eval", description=__doc__)
    parser.add_argument("mode", choices=("rules", "record", "replay"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cases", type=Path, default=Path("eval/cases"))
    parser.add_argument("--splits", nargs="+")
    parser.add_argument("--cache", type=Path, default=_CACHE)
    parser.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT)
    return parser


def _open_chat(
    args: argparse.Namespace, prompt: IntentPrompt, connect: Connect
) -> tuple[Chat, str, str]:
    """The chat for the mode, the model name and the digest."""
    options, cache = OllamaOptions(), args.cache
    if args.mode == "replay":
        model, digest = read_header(cache)
        return CachedChat(ResponseCache(cache, model, digest), None), model, digest
    warm = JsonlTracer(args.out / "traces-warm-up.jsonl", _CLOCK)
    inner, digest = connect(options, prompt, warm)
    return CachedChat(ResponseCache(cache, options.model, digest), inner), options.model, digest


def main(argv: Sequence[str] | None = None, connect: Connect = connect_ollama) -> int:
    args = _parser().parse_args(argv)
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "traces.jsonl").unlink(missing_ok=True)
    splits: list[str] = args.splits or (["train"] if args.mode == "rules" else list(_GATED))
    tracer = JsonlTracer(out / "traces.jsonl", _CLOCK)
    try:
        run = _run(args, splits, tracer, connect)
    except (ProbeStopped, SetupFailed, RunAborted, ValueError, OSError) as exc:
        sys.stderr.write(f"router_eval: {exc}\n")
        return 2
    write_run(out, run)
    return 0


def _run(
    args: argparse.Namespace, splits: list[str], tracer: JsonlTracer, connect: Connect
) -> dict[str, object]:
    prompt = load_prompt(args.prompt)
    options = OllamaOptions()
    run: dict[str, object] = {"splits": splits, "tiers": ["rules"], "model": None, "digest": None,
        "prompt_sha256": None, "rules_sha256": rules_sha256(), "options": None,
        "dev_sample": None}  # fmt: skip
    model = None
    if args.mode != "rules":
        chat, name, digest = _open_chat(args, prompt, connect)
        model = OllamaIntentModel(chat, prompt, options, tracer)
        run |= {"tiers": ["rules", "llm"], "model": name, "digest": digest,
            "prompt_sha256": prompt.sha256, "options": options.model_options()}  # fmt: skip
    counts = probe_splits(args.cases, splits, RouterBench(model, tracer))
    return run | {"cases": counts.cases, "skipped_multi_turn": counts.skipped_multi_turn}


if __name__ == "__main__":
    sys.exit(main())

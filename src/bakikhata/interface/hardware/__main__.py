"""Command: python -m bakikhata.interface.hardware --out eval/runs/hardware/hardware.json.
Starts the app cold under the model lock, times a fixed list of train sentences, writes JSON.
Needs Ollama (and Whisper, if voice is on); run it with nothing else heavy running."""

import argparse
import dataclasses
import json
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.runtime.system_clock import SystemClock
from bakikhata.interface.hardware.measure import HardwareFacts, exclusive_lock, measure

READY_TIMEOUT_S = 600.0


def load_sentences(train: Path, count: int) -> list[str]:
    """The first `count` distinct single-turn sentences of the train file."""
    seen: list[str] = []
    for line in train.read_text(encoding="utf-8-sig").splitlines():
        say = json.loads(line).get("say") if line.strip() else None
        if isinstance(say, str) and say not in seen:
            seen.append(say)
        if len(seen) == count:
            return seen
    raise ValueError(f"the train file has fewer than {count} single-turn sentences")


def facts_json(facts: HardwareFacts, threads: int) -> str:
    body = {**dataclasses.asdict(facts), "threads": threads}
    return json.dumps(body, sort_keys=True, indent=2) + "\n"


def _wait_ready(client: httpx.Client, server: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + READY_TIMEOUT_S
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError("the app exited before it was ready")
        try:
            parts = client.get("/api/health").json()["components"]
        except (httpx.HTTPError, KeyError, ValueError):
            parts = []
        if parts and all(c["readiness"] == "ready" for c in parts):
            return
        time.sleep(1.0)
    raise RuntimeError("the app was not ready in time")


def _request(client: httpx.Client, text: str) -> Callable[[], object]:
    return lambda: client.post("/api/messages", json={"text": text}).raise_for_status()


def _run(args: argparse.Namespace) -> HardwareFacts:
    sentences = load_sentences(args.train, args.sentences)
    clock = SystemClock(ZoneInfo(Settings().timezone))
    with tempfile.TemporaryDirectory() as scratch:
        env = {**os.environ, "BAKIKHATA_KHATA": str(Path(scratch) / "khata.jsonl")}
        cmd = [sys.executable, "-m", "uvicorn", "--factory", "--port", str(args.port),
               "bakikhata.interface.api.composition:serve"]  # fmt: skip
        with subprocess.Popen(cmd, env=env) as server:  # noqa: S603
            try:
                with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=120.0) as c:
                    boot = lambda: _wait_ready(c, server)  # noqa: E731
                    return measure([_request(c, s) for s in sentences], boot, clock, server.pid)
            finally:
                server.terminate()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sentences", type=int, default=30)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--train", type=Path, default=Path("eval/cases/train.jsonl"))
    parser.add_argument("--lock", type=Path, default=Path("/tmp/bakikhata-model.lock"))  # noqa: S108
    args = parser.parse_args(argv)
    with exclusive_lock(args.lock):
        facts = _run(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(facts_json(facts, args.threads), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

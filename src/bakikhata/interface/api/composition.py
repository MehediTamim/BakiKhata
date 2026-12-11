"""The composition root: the only module that reads env vars and builds the adapters."""

import os
import secrets
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI

from bakikhata.application.errors import (
    KhataCorrupted,
    KhataReadFailed,
    ModelReplyInvalid,
    ModelTimedOut,
    ModelUnavailable,
    SpeechUnavailable,
)
from bakikhata.application.intent.cascade import Cascade
from bakikhata.application.ports import Tracer
from bakikhata.application.session import Shop
from bakikhata.domain.conversation.replies_edge import KHATA_DAMAGED, KHATA_UNREADABLE
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.ollama import warm_up as ollama_warm_up
from bakikhata.infrastructure.ollama.client import OllamaClient
from bakikhata.infrastructure.ollama.intent_model import OllamaIntentModel
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT, load_prompt
from bakikhata.infrastructure.runtime.breaker import BreakerState, CircuitBreaker
from bakikhata.infrastructure.runtime.breaker_model import BreakerIntentModel
from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.infrastructure.runtime.system_clock import SystemClock
from bakikhata.infrastructure.runtime.token_bucket import TokenBucket
from bakikhata.infrastructure.speech.audio_prep import AudioLimits, AudioPrep, find_ffmpeg
from bakikhata.infrastructure.speech.whisper import WhisperSpeech, load_model
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from bakikhata.infrastructure.storage.roster_file import load_roster
from bakikhata.infrastructure.tracing.jsonl_tracer import JsonlTracer
from bakikhata.infrastructure.tracing.trace_reader import read_recent
from bakikhata.interface.api.app import AppParts, create_app
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.errors import error_reply
from bakikhata.interface.api.rate_limit import rate_limited
from bakikhata.interface.api.speech_slot import SpeechSlot
from bakikhata.interface.api.startup import open_khata
from bakikhata.interface.api.turn_trace import trace_sink
from bakikhata.interface.api.warm_up import COMPONENTS, WarmStep

ENV_KHATA: Final = "BAKIKHATA_KHATA"
ENV_ROSTER: Final = "BAKIKHATA_ROSTER"
ENV_TRACES: Final = "BAKIKHATA_TRACES"
ENV_WHISPER_DIR: Final = "BAKIKHATA_WHISPER_DIR"
ENV_OLLAMA_URL: Final = "BAKIKHATA_OLLAMA_URL"
ENV_OLLAMA_MODEL: Final = "BAKIKHATA_OLLAMA_MODEL"
ENV_TRACE_TEXT: Final = "BAKIKHATA_TRACE_TEXT"  # "off" (default) | "on"; anything else is a refusal
ENV_VOICE: Final = "BAKIKHATA_VOICE"  # "on" (default) | "off"; anything else is a refusal
_DEFAULT_WHISPER_DIR: Final = "models/whisper-bangla-ct2"
_VOICE_OFF_HINT: Final = "voice off (BAKIKHATA_VOICE)"
TURN_KINDS: Final = ("messages", "voice")


def _switch(env: Mapping[str, str], name: str, default: str) -> bool:
    value = env.get(name, default)
    if value not in ("on", "off"):
        raise ValueError(f"{name} must be on or off")
    return value == "on"


def _voice_on(env: Mapping[str, str]) -> bool:
    return _switch(env, ENV_VOICE, "on")


def _ollama_options(env: Mapping[str, str], settings: Settings) -> OllamaOptions:
    base = OllamaOptions(
        timeout_s=settings.llm_timeout_s, num_predict=settings.budget.max_tokens_per_call
    )
    return OllamaOptions(
        base_url=env.get(ENV_OLLAMA_URL, base.base_url),
        model=env.get(ENV_OLLAMA_MODEL, base.model),
        timeout_s=base.timeout_s,
        num_predict=base.num_predict,
    )


def _breaker_label(board: HealthBoard, settings: Settings) -> Callable[[BreakerState], None]:
    hint = (
        f"breaker open: {settings.breaker.failures} failures, "
        f"retry in {settings.breaker.cooldown_s:.0f} s"
    )

    def show(state: BreakerState) -> None:
        if state is BreakerState.OPEN:
            board.mark_offline("llm", hint)
        elif state is BreakerState.CLOSED:
            board.mark_ready("llm")

    return show


def _llm_step(client: OllamaClient, options: OllamaOptions, tracer: Tracer) -> WarmStep:
    prompt = load_prompt(DEFAULT_PROMPT)

    def run() -> None:
        result = ollama_warm_up.warm_up(client, prompt, options, tracer)
        if isinstance(result, ollama_warm_up.NotReady):
            raise ModelUnavailable(result.hint)

    return WarmStep("llm", run, (ModelUnavailable, ModelTimedOut, ModelReplyInvalid))


def _speech_step(slot: SpeechSlot, model_dir: Path, settings: Settings) -> WarmStep:
    limits = AudioLimits(settings.max_audio_s, settings.max_audio_bytes)

    def run() -> None:
        slot.put(WhisperSpeech(load_model(model_dir), AudioPrep(find_ffmpeg(), limits)))

    return WarmStep("speech", run, (SpeechUnavailable,))


def _conversation(lock: ModelLock, tracer: Tracer, *, trace_text: bool) -> Conversation:
    conversation = Conversation(
        lock, secrets.token_hex(4), tracer, lambda error: error_reply(error)[1].error
    )
    if trace_text:
        conversation.trace_text()
    return conversation


def build_parts(env: Mapping[str, str]) -> AppParts:
    """Raises KhataCorrupted, KhataReadFailed and ValueError (roster, voice setting)."""
    settings = Settings()
    voice = _voice_on(env)
    tz = ZoneInfo(settings.timezone)
    clock = SystemClock(tz)
    store = JsonlKhata(Path(env.get(ENV_KHATA, "var/khata.jsonl")))
    roster = load_roster(
        Path(env.get(ENV_ROSTER, "eval/cases/shop.json")), settings.max_customer_name_chars
    )
    startup = open_khata(store, roster)
    board, lock = HealthBoard(COMPONENTS), ModelLock()
    traces_path = Path(env.get(ENV_TRACES, "var/traces.jsonl"))
    tracer = JsonlTracer(traces_path, clock)
    options = _ollama_options(env, settings)
    client = OllamaClient(httpx.Client(base_url=options.base_url))
    ollama = OllamaIntentModel(client, load_prompt(DEFAULT_PROMPT), options, tracer)
    breaker = CircuitBreaker(settings.breaker, clock)
    model = Cascade(  # rules first; a rules answer never calls the model
        BreakerIntentModel(ollama, breaker, _breaker_label(board, settings)), tracer
    )
    shop = Shop(store, clock, model, settings, tz, roster, threading.Lock())
    steps = [_llm_step(client, options, tracer)]
    slot = SpeechSlot()
    if voice:
        whisper_dir = Path(env.get(ENV_WHISPER_DIR, _DEFAULT_WHISPER_DIR))
        steps.append(_speech_step(slot, whisper_dir, settings))
    else:
        board.mark_offline("speech", _VOICE_OFF_HINT)
    bucket = TokenBucket(settings.rate_limit, clock)
    return AppParts(
        shop=shop,
        lock=lock,
        board=board,
        conversation=_conversation(lock, tracer, trace_text=_switch(env, ENV_TRACE_TEXT, "off")),
        speech=slot,
        startup=startup,
        warm_steps=tuple(steps),
        sink=trace_sink(tracer),
        limit=rate_limited(bucket),
        traces=lambda limit: read_recent(traces_path, limit, TURN_KINDS),
    )


def serve() -> FastAPI:
    """The uvicorn --factory target. A refusal is a SystemExit message, never a traceback."""
    try:
        return create_app(build_parts(os.environ))
    except KhataCorrupted as error:
        raise SystemExit(
            f"{KHATA_DAMAGED} (line {error.line_number}: {error.reason}); run: bakikhata verify"
        ) from error
    except KhataReadFailed as error:
        raise SystemExit(f"{KHATA_UNREADABLE}: {error}") from error
    except ValueError as error:
        raise SystemExit(str(error)) from error

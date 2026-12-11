"""Plays each eval case through the real system and the probe, writing one trace per step.
Labels reach only the simulated shopkeeper; the model sees only the said sentence."""

import threading
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from eval.load import load_cases
from eval.schema import Case, Expectation
from eval.shopkeeper import answer, kind_of
from eval.trace_rows import expectation

from bakikhata.application.ports import IntentModel, Tracer, TraceValue
from bakikhata.application.reply_trace import reply_fields
from bakikhata.application.session import Message, Reply, Session, Shop
from bakikhata.application.take_message import take_message
from bakikhata.domain.conversation.customer_pick import PickContext, last_customer
from bakikhata.domain.conversation.dialogue_states import AwaitingField, AwaitingYesNo
from bakikhata.domain.conversation.dialogue_words import YES_WORDS
from bakikhata.domain.customers.customer import Customer
from bakikhata.domain.customers.roster import shop_book
from bakikhata.domain.language.normalize import normalize
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.ollama.response_cache import CacheMiss, RunAborted
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from bakikhata.interface.ablation.probe import model_outcome, probe_fields
from bakikhata.interface.ablation.shop_state import ReplayClock, SeedPlan, seed_khata, to_customer

from eval.schema import Customer as CaseCustomer  # isort: skip

_MAX_ANSWERS = 2
_ANSWER_DELAY_S = 5


@dataclass(frozen=True, slots=True)
class Bench:
    model: IntentModel
    tracer: Tracer
    settings: Settings
    shop_roster: tuple[CaseCustomer, ...]
    workdir: Path  # one khata file per case inside it
    system: IntentModel | None = None  # None: the system uses `model` (run 6 sets it)
    probe: bool = True


class CaseStopped(Exception):  # noqa: N818 (name fixed by the plan's CacheMiss/RunAborted rule)
    def __init__(self, case_id: str) -> None:
        super().__init__(f"stopped at case {case_id}")
        self.case_id = case_id


@dataclass(frozen=True, slots=True)
class _Stage:
    case: Case
    split: str
    store: JsonlKhata
    clock: ReplayClock
    shop: Shop
    roster: tuple[Customer, ...]
    bench: Bench


def _open(case: Case, split: str, bench: Bench) -> _Stage:
    settings = bench.settings
    tz = ZoneInfo(settings.timezone)
    clock = ReplayClock(datetime.fromisoformat(case.now))
    cases_roster = (*bench.shop_roster, *case.seed.extra_customers)
    store = JsonlKhata(bench.workdir / f"{case.id}.jsonl")
    seed_khata(store, SeedPlan(cases_roster, case.seed, clock.now(), tz), settings)
    roster = tuple(map(to_customer, cases_roster))
    model = bench.system or bench.model
    shop = Shop(store, clock, model, settings, tz, roster, threading.Lock())
    return _Stage(case, split, store, clock, shop, roster, bench)


def _waiting(session: Session) -> str | None:
    if isinstance(session.dialogue, AwaitingYesNo):
        return "yes_no"
    return "field" if isinstance(session.dialogue, AwaitingField) else None


def _lines(stage: _Stage) -> int:
    return len(stage.store.load().khata.lines)


def _probe(stage: _Stage, turn: int, say: str) -> None:
    khata = stage.store.load().khata
    book = shop_book(stage.roster, khata.customers_added())
    ttl = stage.bench.settings.context_ttl_s
    context = PickContext(book, last_customer(khata), stage.clock.now(), ttl)
    text = normalize(say)
    with stage.bench.tracer.request("eval_probe") as span:
        span.note(case_id=stage.case.id, split=stage.split, turn=turn)
        outcome, label = model_outcome(stage.bench.model, text)
        span.note(llm_outcome=label, **probe_fields(outcome, text, context))


@dataclass(frozen=True, slots=True)
class _Step:
    kind: str
    turn: int
    text: str


def _say(stage: _Stage, step: _Step, session: Session, extra: dict[str, TraceValue]) -> Reply:
    text = step.text
    with stage.bench.tracer.request(step.kind) as span:
        span.note(case_id=stage.case.id, split=stage.split, turn=step.turn)
        before = _lines(stage)
        span.note(was_awaiting=_waiting(session), said_yes=normalize(text) in YES_WORDS)
        reply = take_message(Message(text), session, stage.shop)
        span.note(**reply_fields(reply), lines_written=_lines(stage) - before, **extra)
    return reply


def _shopkeeper(stage: _Stage, gold: Expectation, reply: Reply) -> None:
    """Answers a read-back only, at most twice; a question stays unanswered."""
    given: list[str] = []
    while isinstance(reply.session.dialogue, AwaitingYesNo) and len(given) < _MAX_ANSWERS:
        stage.clock.advance(_ANSWER_DELAY_S)
        read_back = expectation(reply_fields(reply))
        text = answer(read_back, gold, corrected=any(kind_of(t) == "amount" for t in given))
        given.append(text)
        extra: dict[str, TraceValue] = {"answer": kind_of(text), "answer_no": len(given)}
        reply = _say(stage, _Step("eval_answer", 0, text), reply.session, extra)


def record_case(case: Case, split: str, bench: Bench) -> None:
    stage = _open(case, split, bench)
    session = Session()
    for number, turn in enumerate(case.turns):
        stage.clock.advance(turn.after_s)
        if turn.expect is not None and bench.probe:
            _probe(stage, number, turn.say)
        reply = _say(stage, _Step("eval_turn", number, turn.say), session, {})
        session = reply.session
        if len(case.turns) == 1 and turn.expect is not None:
            _shopkeeper(stage, turn.expect, reply)


def record_splits(
    cases_dir: Path, splits: Sequence[str], limit: int | None, bench: Bench
) -> dict[str, int]:
    done: dict[str, int] = {}
    for split in splits:
        cases = load_cases(cases_dir / f"{split}.jsonl")[:limit]
        for case in cases:
            try:
                record_case(case, split, bench)
            except (CacheMiss, RunAborted) as exc:
                raise CaseStopped(case.id) from exc
        done[split] = len(cases)
    return done

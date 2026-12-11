"""The router probe: per labelled turn, what the rules said and what the LLM said.
The LLM call is the ablation recorder's request, so replay reads the
recorder's cache and spends no model time."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from eval.load import load_cases

from bakikhata.application.errors import ModelReplyInvalid, ModelTimedOut
from bakikhata.application.intent.rules import Abstained, RulesAnswer, read_by_rules
from bakikhata.application.ports import Attempt, IntentModel, Tracer, TraceValue
from bakikhata.domain.conversation.intent import IntentProposal
from bakikhata.domain.language.normalize import normalize
from bakikhata.infrastructure.ollama.response_cache import CacheMiss, RunAborted

LlmOutcome = Literal["valid_first", "valid_retry", "invalid", "timeout"]


def read_llm(model: IntentModel, text: str) -> tuple[IntentProposal | None, LlmOutcome]:
    """FIRST, then one RETRY after an invalid reply; the same order as the ablation recorder."""
    try:
        return model.read_intent(text, Attempt.FIRST), "valid_first"
    except ModelTimedOut:
        return None, "timeout"
    except ModelReplyInvalid:
        pass
    try:
        return model.read_intent(text, Attempt.RETRY), "valid_retry"
    except ModelTimedOut:
        return None, "timeout"
    except ModelReplyInvalid:
        return None, "invalid"


def rules_fields(answer: RulesAnswer | Abstained) -> dict[str, TraceValue]:
    if isinstance(answer, RulesAnswer):
        return {
            "rules.outcome": "answered",
            "rules.intent": answer.proposal.intent.value,
            "rules.pattern": answer.pattern,
            "rules.reason": None,
        }
    return {
        "rules.outcome": "abstained",
        "rules.intent": None,
        "rules.pattern": ",".join(answer.patterns) or None,
        "rules.reason": answer.reason,
    }


@dataclass(frozen=True, slots=True)
class RouterBench:
    model: IntentModel | None  # None: rules only
    tracer: Tracer


def probe_turn(text: str, bench: RouterBench) -> dict[str, TraceValue]:
    with bench.tracer.span("router.rules") as span:
        fields = rules_fields(read_by_rules(text))
        span.note(**{key.removeprefix("rules."): value for key, value in fields.items()})
    if bench.model is None:
        return {**fields, "llm.outcome": "skipped", "llm.intent": None}
    proposal, outcome = read_llm(bench.model, text)
    intent = None if proposal is None else proposal.intent.value
    return {**fields, "llm.outcome": outcome, "llm.intent": intent}


@dataclass(frozen=True, slots=True)
class ProbeCounts:
    cases: dict[str, int]
    skipped_multi_turn: dict[str, int]


class ProbeStopped(Exception):  # noqa: N818 (name fixed by the plan)
    def __init__(self, case_id: str) -> None:
        super().__init__(f"stopped at case {case_id}")
        self.case_id = case_id


def probe_splits(cases_dir: Path, splits: Sequence[str], bench: RouterBench) -> ProbeCounts:
    done = dict.fromkeys(splits, 0)
    skipped = dict.fromkeys(splits, 0)
    for split in splits:
        for case in load_cases(cases_dir / f"{split}.jsonl"):
            if len(case.turns) > 1:
                skipped[split] += 1
            elif case.turns[0].expect is not None:
                _probe_case(case.id, split, case.turns[0].say, bench)
                done[split] += 1
    return ProbeCounts(done, skipped)


def _probe_case(case_id: str, split: str, say: str, bench: RouterBench) -> None:
    try:
        with bench.tracer.request("router_probe") as span:
            span.note(case_id=case_id, split=split, turn=0)
            span.note(**probe_turn(normalize(say), bench))
    except (CacheMiss, RunAborted) as exc:
        raise ProbeStopped(case_id) from exc

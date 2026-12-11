"""The whole decision path of one turn: every stage and guard of the pipeline, in order, each with
a status. A pure function over the already-traced fields; it reads no clock, file or model.

Only what the trace recorded is known. "used", "fired" and "blocked" come from recorded facts.
"passed" and "skipped" are DERIVED, never recorded separately: "passed" means "not triggered" (a
guard absent from the traced list ran and found nothing, or the trace cannot tell), and "skipped"
means an earlier stage ended the turn or the stage does not apply to this kind of turn."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Final

from bakikhata.application.decision_facts import Facts, facts_of
from bakikhata.application.decision_steps import (
    Status,
    amount_step,
    customer_step,
    direction_step,
    guard_step,
    llm_step,
    normalize_step,
    read_back_step,
    rules_step,
    source_step,
    speech_step,
    write_step,
)
from bakikhata.application.guard_catalogue import FIRED_BY, GUARD_NAMES, OUTSIDE_LIST
from bakikhata.application.ports import SpanRecord, TraceValue


@dataclass(frozen=True, slots=True)
class Step:
    stage: str
    name: str
    status: Status
    detail: str


_Build = Callable[[Facts], tuple[Status, str]]
_Entry = tuple[str, str, _Build]  # stage, step name, how to read its status from the facts


def _entries() -> list[_Entry]:
    fixed: list[_Entry] = [
        ("input", "source", source_step),
        ("input", "speech_confidence", speech_step),
        ("normalize", "normalize", normalize_step),
        ("rules", "rules_tier", rules_step),
        ("llm", "llm_tier", llm_step),
        ("scope", "scope", partial(guard_step, name="scope")),
        ("customer", "customer_match", customer_step),
        ("direction", "direction", direction_step),
        ("amount", "amount", amount_step),
    ]
    listed = [n for n in GUARD_NAMES if n not in OUTSIDE_LIST]
    per_guard: list[_Entry] = [("guard", n, partial(guard_step, name=n)) for n in listed]
    tail: list[_Entry] = [
        ("read_back", "read_back", read_back_step),
        ("write", "write", write_step),
    ]
    return [*fixed, *per_guard, *tail]


_ENTRIES: Final = _entries()


def _ended_after(facts: Facts, name: str) -> bool:
    """Whether the turn stopped at this step, so every later step is skipped."""
    if name == "source":
        return facts.is_error
    if name == "llm_tier":
        return facts.model_failure is not None
    return name == "scope" and "decline" in facts.guards


def decision_path(
    fields: Mapping[str, TraceValue], spans: Sequence[SpanRecord], route: str
) -> list[Step]:
    facts = facts_of(fields, spans, route)
    path: list[Step] = []
    ended = False
    for stage, name, build in _ENTRIES:
        if ended:
            path.append(Step(stage, name, "skipped", "an earlier stage ended the turn"))
            continue
        status, detail = build(facts)
        path.append(Step(stage, name, status, detail))
        ended = ended or _ended_after(facts, name)
    return path


__all__ = ["FIRED_BY", "GUARD_NAMES", "Step", "decision_path"]

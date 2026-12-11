"""One builder per pipeline step: the recorded facts in, a (status, detail) out. Details are short
ASCII sentences; they never carry message text, a phone number or an amount."""

from typing import Final, Literal

from bakikhata.application.decision_facts import Facts
from bakikhata.application.guard_catalogue import FIRED_BY
from bakikhata.domain.conversation.intent import ENTRY_INTENTS, REVERSAL_INTENTS, Intent

Status = Literal["used", "fired", "passed", "blocked", "skipped"]
Result = tuple[Status, str]

# The labels that belong to customer matching, not to a guard module.
_CUSTOMER_LABELS: Final = frozenset(
    {"ask:customer", "ask:which_customer", "ask:new_customer", "ask:confirm_name"}
)
_NO_ENTRY_GUARDS: Final = frozenset(
    {"future_tense", "direction_agreement", "two_amounts", "per_unit", "required_fields",
     "new_customer"}
)  # fmt: skip
_TURN_ENDED: Final = "an earlier stage ended the turn"


def source_step(f: Facts) -> Result:
    kind = "voice transcript" if f.is_voice else "typed text"
    ended = f" ended in error: {f.outcome}" if f.is_error else ""
    return "used", f"input is {kind}{ended}"


def speech_step(f: Facts) -> Result:
    if not f.is_voice:
        return "skipped", "typed text has no speech confidence"
    return "passed", "not triggered (the trace keeps only a guard that fired)"


def normalize_step(f: Facts) -> Result:
    if f.answering:
        return "used", "answer text normalised"
    return "used", "text normalised before reading"


def rules_step(f: Facts) -> Result:
    span = f.rules
    if span is None:
        return "skipped", "no rules span recorded (answering a waiting question or rules not run)"
    if span.fields.get("outcome") == "answered":
        return "used", f"rules matched pattern {span.fields.get('pattern') or 'unknown'}"
    return "passed", f"rules abstained: {span.fields.get('reason') or 'no pattern'}"


def llm_step(f: Facts) -> Result:
    if f.model_failure is not None:
        return "blocked", f"model failed: {f.model_failure}{_calls(f)}"
    if not f.llm:
        return "skipped", _no_call_reason(f)
    return "used", _calls(f).lstrip(", ")


def _no_call_reason(f: Facts) -> str:
    if f.rules is not None and f.rules.fields.get("outcome") == "answered":
        return "rules decided, the model was not called"
    return "no model call recorded"


def _calls(f: Facts) -> str:
    if not f.llm:
        return ""
    ms = round(sum(s.ms for s in f.llm))
    cached = sum(1 for s in f.llm if s.fields.get("cached") is True)
    bad = [
        str(s.fields["outcome"]) for s in f.llm if s.fields.get("outcome") not in (None, "valid")
    ]
    parts = [f"{len(f.llm)} call(s), {ms} ms", f"retries {len(f.llm) - 1}"]
    parts.append(f"{cached} cached" if cached else "live")
    return ", " + ", ".join([*parts, *(f"failure {kind}" for kind in bad)])


def customer_step(f: Facts) -> Result:
    asked = [g for g in f.guards if g in _CUSTOMER_LABELS]
    if asked:
        return "fired", f"customer not settled, asked: {','.join(asked)}"
    if f.customer_source is not None:
        return "used", f"customer taken from {f.customer_source}"
    return "passed", "no customer recorded for this turn"


def direction_step(f: Facts) -> Result:
    if "ask:direction" in f.guards:
        return "fired", "direction unclear, the shopkeeper was asked"
    if f.direction is not None:
        return "used", f"lexicon direction: {f.direction}"
    return "passed", "direction not recorded"


def amount_step(f: Facts) -> Result:
    if f.amount == "whole_balance":
        return "used", "settle in full: amount is the balance from the ledger"
    if f.amount == "one":
        return "used", "one amount read by the code lexicon"
    if f.amount is not None:
        return "fired", f"amount reading: {f.amount}"
    return "passed", "amount not recorded"


def guard_step(f: Facts, name: str) -> Result:
    labels = [g for g in f.guards if FIRED_BY.get(g) == name]
    if labels:
        return "fired", f"fired: {','.join(labels)}"
    if _not_applicable(f, name):
        return "skipped", "not an entry intent"
    if f.answering and f.tier is None and not f.guards:
        return "skipped", "answering a waiting question, guards ran on the earlier turn"
    return "passed", "not triggered"


def _not_applicable(f: Facts, name: str) -> bool:
    if f.intent is None or name not in _NO_ENTRY_GUARDS:
        return False
    return Intent(f.intent) not in ENTRY_INTENTS | REVERSAL_INTENTS if _known(f.intent) else False


def _known(intent: str) -> bool:
    return intent in {i.value for i in Intent}


def read_back_step(f: Facts) -> Result:
    if f.wrote:
        return "used", "shown and answered yes"
    if f.awaiting == "yes_no":
        return "used", "shown, waiting for yes or no"
    if f.answering:
        return "used", "answered without a write (no, cancel or a change)"
    return "skipped", "no entry reached the read-back"


def write_step(f: Facts) -> Result:
    if f.wrote:
        return "used", "committed to the ledger after an explicit yes"
    if any(g.startswith("refuse:") for g in f.guards):
        return "blocked", "refused by a guard, nothing written"
    return "skipped", "nothing written this turn"

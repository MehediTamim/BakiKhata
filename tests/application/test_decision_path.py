"""decision_path: the traced facts of one turn as the full, ordered path through the pipeline."""

import pkgutil
from collections.abc import Mapping

from bakikhata.application.decision_path import FIRED_BY, GUARD_NAMES, decision_path
from bakikhata.application.ports import SpanRecord, TraceValue
from bakikhata.domain.conversation import guards


def _path(
    fields: Mapping[str, TraceValue], spans: tuple[SpanRecord, ...] = (), route: str = "messages"
) -> dict[str, tuple[str, str]]:
    return {s.name: (s.status, s.detail) for s in decision_path(fields, spans, route)}


def _status(
    fields: Mapping[str, TraceValue], spans: tuple[SpanRecord, ...] = (), route: str = "messages"
) -> dict[str, str]:
    return {name: status for name, (status, _) in _path(fields, spans, route).items()}


RULES_HIT = SpanRecord("router.rules", 1.0, {"outcome": "answered", "pattern": "credit_verb"})
RULES_MISS = SpanRecord("router.rules", 1.0, {"outcome": "abstained", "reason": "no_pattern"})
LLM_OK = SpanRecord("llm.intent", 300.0, {"outcome": "valid", "cached": False, "attempt": "first"})


def test_catalogue_is_exactly_the_guard_modules_of_the_package() -> None:
    modules = {m.name for m in pkgutil.iter_modules(guards.__path__)} - {"result"}
    assert set(GUARD_NAMES) == modules
    assert len(GUARD_NAMES) == len(set(GUARD_NAMES))


def test_every_fired_label_names_a_real_guard() -> None:
    assert set(FIRED_BY.values()) <= set(GUARD_NAMES)


def test_path_has_every_step_in_pipeline_order_for_any_turn() -> None:
    names = [s.name for s in decision_path({}, (), "messages")]
    assert names[:5] == ["source", "speech_confidence", "normalize", "rules_tier", "llm_tier"]
    assert names[-2:] == ["read_back", "write"]
    assert set(GUARD_NAMES) <= set(names)
    assert len(names) == len(set(names))


def test_a_rules_turn_skips_the_model_and_passes_unfired_guards() -> None:
    fields = {
        "outcome": "do",
        "tier": "rules",
        "guards": "confirm:confirm_duplicate",
        "intent": "add_credit",
        "awaiting": "yes_no",
        "customer_source": "said",
    }
    path = _path(fields, (RULES_HIT,))
    assert path["rules_tier"][0] == "used"
    assert "credit_verb" in path["rules_tier"][1]
    assert path["llm_tier"][0] == "skipped"
    assert path["duplicate"][0] == "fired"
    assert path["amount_cap"][0] == "passed"
    assert path["customer_match"][0] == "used"
    assert path["read_back"][0] == "used"
    assert path["write"][0] == "skipped"


def test_an_llm_turn_reports_cache_time_and_retries() -> None:
    retry = SpanRecord("llm.intent", 40.0, {"outcome": "valid", "cached": True})
    bad = SpanRecord("llm.intent", 90.0, {"outcome": "invalid"})
    path = _path({"outcome": "ask", "tier": "llm"}, (RULES_MISS, bad, retry))
    assert path["rules_tier"][0] == "passed"
    status, detail = path["llm_tier"]
    assert status == "used"
    assert "retries 1" in detail and "invalid" in detail and "cached" in detail


def test_a_model_failure_blocks_the_model_and_skips_everything_after() -> None:
    fields = {"outcome": "ask", "model_failure": "timeout", "tier": None}
    status = _status(fields, (RULES_MISS, SpanRecord("llm.intent", 9000.0, {"outcome": "timeout"})))
    assert status["llm_tier"] == "blocked"
    assert status["scope"] == "skipped"
    assert status["credit_limit"] == "skipped"
    assert status["read_back"] == "skipped"
    assert status["write"] == "skipped"


def test_a_scope_decline_ends_the_turn_at_the_scope_guard() -> None:
    status = _status({"outcome": "decline", "tier": "llm", "guards": "decline"}, (LLM_OK,))
    assert status["scope"] == "fired"
    assert status["customer_match"] == "skipped"
    assert status["per_unit"] == "skipped"


def test_a_refusal_blocks_the_write() -> None:
    fields = {"outcome": "refuse", "tier": "rules", "guards": "refuse:over_limit"}
    status = _status(fields, (RULES_HIT,))
    assert status["credit_limit"] == "fired"
    assert status["write"] == "blocked"


def test_a_committed_yes_turn_shows_the_write_and_skips_reading() -> None:
    fields: dict[str, TraceValue] = {
        "outcome": "do",
        "answering": True,
        "wrote": True,
        "awaiting": None,
    }
    status = _status(fields)
    assert status["rules_tier"] == "skipped"
    assert status["llm_tier"] == "skipped"
    assert status["amount_cap"] == "skipped"
    assert status["read_back"] == "used"
    assert status["write"] == "used"


def test_an_error_turn_skips_every_stage_after_the_input() -> None:
    status = _status({"outcome": "busy"})
    assert status["source"] == "used"
    assert {status[n] for n in ("rules_tier", "scope", "write")} == {"skipped"}


def test_voice_has_a_speech_confidence_step_and_text_skips_it() -> None:
    assert _status({"outcome": "do"}, route="messages")["speech_confidence"] == "skipped"
    assert _status({"outcome": "do"}, route="voice")["speech_confidence"] == "passed"
    assert "voice" in _path({"outcome": "do"}, route="voice")["source"][1]


def test_direction_and_amount_come_from_the_new_facts() -> None:
    fields = {
        "outcome": "ask",
        "direction": "payment",
        "amount_kind": "whole_balance",
        "tier": "rules",
    }
    path = _path(fields, (RULES_HIT,))
    assert path["direction"][0] == "used" and "payment" in path["direction"][1]
    assert path["amount"][0] == "used" and "balance" in path["amount"][1]


def test_asked_direction_and_two_amounts_fire_their_steps() -> None:
    fields = {"outcome": "ask", "guards": "ask:direction,ask:one_entry", "direction": "none"}
    status = _status(fields)
    assert status["direction"] == "fired"
    assert status["direction_agreement"] == "fired"
    assert status["two_amounts"] == "fired"


def test_a_question_intent_skips_the_entry_guards() -> None:
    status = _status({"outcome": "do", "intent": "balance", "tier": "rules"}, (RULES_HIT,))
    assert status["per_unit"] == "skipped"
    assert status["future_tense"] == "skipped"


def test_old_lines_without_new_fields_still_make_a_full_path() -> None:
    path = decision_path({"outcome": "do", "tier": "llm", "guards": ""}, (), "messages")
    assert len(path) > 15
    assert all(s.status in {"used", "fired", "passed", "blocked", "skipped"} for s in path)
    assert all(s.detail.isascii() for s in path)

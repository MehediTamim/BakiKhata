"""The recorder over scripted chat: probe, turn and answer rows, shared model calls, replay."""

from dataclasses import replace
from pathlib import Path

from eval.schema import Seed, SeedEntry, Turn

from bakikhata.domain.language.normalize import normalize
from bakikhata.interface.ablation.recorder import record_case, record_splits
from tests.infrastructure.ollama.sentence_chat import SentenceChat
from tests.interface.ablation.recorder_kit import (
    CREDIT,
    SAY,
    bench,
    credit_case,
    fields,
    gold,
    make_case,
    records,
    write_cases,
)

KEY = normalize(SAY)
RAW_FIELDS = {"trace_id", "started_at", "total_ms"}


def _kinds(tmp_path: Path) -> list[object]:
    return [r["kind"] for r in records(tmp_path)]


def test_single_turn_case_records_probe_turn_and_answer(tmp_path: Path) -> None:
    record_case(credit_case(), "heldout", bench(tmp_path, SentenceChat({KEY: CREDIT})))
    rows = records(tmp_path)
    assert _kinds(tmp_path) == ["eval_probe", "eval_turn", "eval_answer"]
    assert fields(rows[0])["r4.customer"] == "c01"
    assert fields(rows[1])["awaiting"] == "yes_no"
    last = fields(rows[2])
    assert (last["answer"], last["answer_no"], last["was_awaiting"]) == ("yes", 1, "yes_no")
    assert (last["said_yes"], last["lines_written"]) == (True, 1)


def test_amount_mismatch_gets_one_correction(tmp_path: Path) -> None:
    record_case(credit_case(amount=600), "heldout", bench(tmp_path, SentenceChat({KEY: CREDIT})))
    answers = [fields(r)["answer"] for r in records(tmp_path) if r["kind"] == "eval_answer"]
    assert answers == ["amount", "yes"]
    written = [fields(r)["lines_written"] for r in records(tmp_path) if r["kind"] == "eval_answer"]
    assert written == [0, 1]


def test_seed_balance_reaches_the_policy(tmp_path: Path) -> None:
    case = credit_case(seed=Seed(balances={"c01": 4800}))
    record_case(case, "heldout", bench(tmp_path, SentenceChat({KEY: CREDIT})))
    rows = records(tmp_path)
    assert fields(rows[1])["behaviour"] == "refuse"
    assert "eval_answer" not in _kinds(tmp_path)


def test_seed_today_entry_is_a_duplicate(tmp_path: Path) -> None:
    seed = Seed(today=(SeedEntry("c01", "credit", 500, 30),))
    record_case(credit_case(seed=seed), "heldout", bench(tmp_path, SentenceChat({KEY: CREDIT})))
    assert fields(records(tmp_path)[1])["ask_for"] == "confirm_duplicate"


def test_followup_turns_run_in_time_order(tmp_path: Path) -> None:
    follow = "ওর ২০০ টাকা বাকি লেখো"
    credit = '{"intent": "add_credit", "customer_text": "ওর", "amount_text": "২০০"}'
    case = make_case(
        "fu-0001",
        [
            Turn(SAY, 0, gold("add_credit", 500, "c01")),
            Turn("হ্যাঁ", 10, None),
            Turn(follow, 30, gold("add_credit", 200, "c01")),
        ],
    )
    chat = SentenceChat({KEY: CREDIT, normalize(follow): credit})
    record_case(case, "followups", bench(tmp_path, chat))
    rows = records(tmp_path)
    assert _kinds(tmp_path) == ["eval_probe", "eval_turn", "eval_turn", "eval_probe", "eval_turn"]
    assert fields(rows[-1])["customer"] == "c01"
    assert [fields(r)["turn"] for r in rows if r["kind"] == "eval_probe"] == [0, 2]


def test_model_failure_asks_intent_in_every_run(tmp_path: Path) -> None:
    chat = SentenceChat({KEY: ["not json", "still not json"]})
    record_case(credit_case(), "heldout", bench(tmp_path, chat))
    probe = fields(records(tmp_path)[0])
    assert probe["llm_outcome"] == "invalid"
    assert [probe[f"r{n}.ask_for"] for n in range(1, 5)] == ["intent"] * 4


def test_probe_and_system_share_one_model_call(tmp_path: Path) -> None:
    chat = SentenceChat({KEY: CREDIT})
    record_case(credit_case(), "heldout", bench(tmp_path, chat))
    assert chat.calls == 1
    turn = records(tmp_path)[1]
    spans = turn["spans"]
    assert isinstance(spans, list)
    assert [s["fields"]["cached"] for s in spans if s["name"] == "llm.intent"] == [True]


def test_model_sees_only_said_sentences(tmp_path: Path) -> None:
    chat = SentenceChat({KEY: CREDIT})
    record_case(credit_case(amount=600), "heldout", bench(tmp_path, chat))
    seen = {str(b["messages"][-1]["content"]).rsplit("Message: ", 1)[1] for b in chat.bodies}  # type: ignore[index]
    assert seen == {KEY}


def test_record_splits_counts_cases(tmp_path: Path) -> None:
    root = write_cases(tmp_path / "cases", "heldout", [credit_case(), credit_case("ho-0002")])
    counts = record_splits(root, ["heldout"], 1, bench(tmp_path, SentenceChat({KEY: CREDIT})))
    assert counts == {"heldout": 1}


def _stable(tmp_path: Path, tag: str) -> list[dict[str, object]]:
    rows = records(tmp_path, tag)
    for row in rows:
        for key in RAW_FIELDS:
            row.pop(key)
        for span in row["spans"]:  # type: ignore[attr-defined]
            span.pop("ms")
            span["fields"].pop("cached", None)  # a record run misses, its replay hits
    return rows


def test_replay_reproduces_the_record(tmp_path: Path) -> None:
    record_case(credit_case(amount=600), "heldout", bench(tmp_path, SentenceChat({KEY: CREDIT})))
    record_case(credit_case(amount=600), "heldout", bench(tmp_path, None, tag="-replay"))
    assert _stable(tmp_path, "") == _stable(tmp_path, "-replay")


def test_no_probe_skips_the_probe_row(tmp_path: Path) -> None:
    quiet = replace(bench(tmp_path, SentenceChat({KEY: CREDIT})), probe=False)
    record_case(credit_case(), "heldout", quiet)
    assert _kinds(tmp_path) == ["eval_turn", "eval_answer"]


def test_system_model_answers_the_turns(tmp_path: Path) -> None:
    chat = SentenceChat({KEY: CREDIT})
    other = SentenceChat({KEY: '{"intent": "balance", "customer_text": "করিম", "amount_text": ""}'})
    split = bench(tmp_path, chat)
    system = bench(tmp_path, other, tag="-sys").model
    record_case(credit_case(), "heldout", replace(split, system=system))
    assert (chat.calls, other.calls) == (1, 1)  # the probe asks `model`, the turn asks `system`
    assert fields(records(tmp_path)[1])["intent"] == "balance"

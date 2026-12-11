from bakikhata.interface.api.turn_trace import note_turn, trace_sink
from bakikhata.interface.api.turns import TurnRecord
from tests.fakes.tracer import RecordingTracer


def test_each_turn_becomes_one_trace_record() -> None:
    tracer = RecordingTracer()
    sink = trace_sink(tracer)

    sink(TurnRecord(route="messages", outcome="ask", elapsed_ms=12))
    sink(TurnRecord(route="voice", outcome="ask", elapsed_ms=30))

    assert [r.kind for r in tracer.records] == ["messages", "voice"]


def test_trace_carries_every_turn_field() -> None:
    tracer = RecordingTracer()

    trace_sink(tracer)(
        TurnRecord(
            route="voice",
            outcome="confirm",
            elapsed_ms=420,
            tier="T2",
            guards=("amount_guard", "direction_guard"),
            customer_source="code",
            model_failure="llm_timeout",
        )
    )

    record = tracer.last()
    assert record is not None
    assert record.fields == {
        "outcome": "confirm",
        "elapsed_ms": 420,
        "tier": "T2",
        "guards": "amount_guard,direction_guard",
        "customer_source": "code",
        "model_failure": "llm_timeout",
    }


def test_empty_guards_and_missing_fields_are_traced_as_empty_and_none() -> None:
    tracer = RecordingTracer()

    trace_sink(tracer)(TurnRecord(route="messages", outcome="ask", elapsed_ms=1))

    record = tracer.last()
    assert record is not None
    assert record.fields["guards"] == ""
    assert record.fields["tier"] is None
    assert record.fields["model_failure"] is None


def test_error_turns_are_traced_with_their_kind() -> None:
    tracer = RecordingTracer()

    trace_sink(tracer)(TurnRecord(route="messages", outcome="busy", elapsed_ms=5))

    record = tracer.last()
    assert record is not None
    assert record.fields["outcome"] == "busy"


def test_note_turn_notes_the_same_fields_on_an_open_request() -> None:
    tracer = RecordingTracer()
    with tracer.request("messages") as span:
        note_turn(span, TurnRecord("messages", "ask", 9, guards=("a", "b")))

    record = tracer.last()
    assert record is not None
    assert (record.kind, record.fields["outcome"], record.fields["guards"]) == (
        "messages",
        "ask",
        "a,b",
    )


def test_text_chars_is_noted_only_when_known() -> None:
    tracer = RecordingTracer()
    sink = trace_sink(tracer)
    sink(TurnRecord(route="messages", outcome="do", elapsed_ms=1, text_chars=9))
    sink(TurnRecord(route="messages", outcome="do", elapsed_ms=1))
    assert tracer.records[0].fields["text_chars"] == 9
    assert "text_chars" not in tracer.records[1].fields


def test_decision_facts_are_noted_only_when_known() -> None:
    tracer = RecordingTracer()
    sink = trace_sink(tracer)
    sink(
        TurnRecord(
            "messages", "do", 1, intent="add_credit", direction="credit", amount_kind="one",
            awaiting="yes_no", wrote=True, answering=True,
        )
    )  # fmt: skip
    sink(TurnRecord("messages", "do", 1))
    assert tracer.records[0].fields["intent"] == "add_credit"
    assert tracer.records[0].fields["direction"] == "credit"
    assert tracer.records[0].fields["amount_kind"] == "one"
    assert tracer.records[0].fields["awaiting"] == "yes_no"
    assert tracer.records[0].fields["wrote"] is True
    assert tracer.records[0].fields["answering"] is True
    for key in ("intent", "direction", "amount_kind", "awaiting", "wrote", "answering"):
        assert key not in tracer.records[1].fields

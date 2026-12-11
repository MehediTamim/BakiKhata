"""Turn records as trace records: one TurnRecord, one trace record of kind `route`."""

from bakikhata.application.ports import Span, Tracer
from bakikhata.interface.api.turns import TurnRecord, TurnSink


def note_turn(span: Span, turn: TurnRecord) -> None:
    """Note a turn's fields on an open request.

    The trace value type has no tuples, so `guards` is one comma-joined string ("" when
    none). No message text, transcript or phone number is carried, unless the
    opt-in `text` is set.
    """
    span.note(
        outcome=turn.outcome,
        elapsed_ms=turn.elapsed_ms,
        tier=turn.tier,
        guards=",".join(turn.guards),
        customer_source=turn.customer_source,
        model_failure=turn.model_failure,
    )
    if turn.text_chars is not None:
        span.note(text_chars=turn.text_chars)
    if turn.turn is not None:
        span.note(turn=turn.turn)
    if turn.text is not None:
        span.note(text=turn.text)
    _note_decision_facts(span, turn)


def _note_decision_facts(span: Span, turn: TurnRecord) -> None:
    """The facts the decision path cannot derive. Unknown ones are left out, never None."""
    known = {
        "intent": turn.intent,
        "direction": turn.direction,
        "amount_kind": turn.amount_kind,
        "awaiting": turn.awaiting,
        "wrote": turn.wrote or None,
        "answering": turn.answering or None,
        "source": turn.source,
    }
    span.note(**{key: value for key, value in known.items() if value is not None})


def trace_sink(tracer: Tracer) -> TurnSink:
    """The sink for turns that never reached Conversation (edge and error replies)."""

    def write(turn: TurnRecord) -> None:
        with tracer.request(turn.route) as span:
            note_turn(span, turn)

    return write

"""The shop's one Session and the model lock around each whole turn."""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import Literal

from bakikhata.application.ports import Span, SpeechToText, Tracer, Transcript
from bakikhata.application.reply_trace import awaiting_of
from bakikhata.application.session import Message, Reply, Session, Shop
from bakikhata.application.take_message import take_message
from bakikhata.application.take_voice import NotHeard, take_voice
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.infrastructure.tracing.phone_mask import PHONE
from bakikhata.interface.api.turn_trace import note_turn
from bakikhata.interface.api.turns import TurnRecord, mark_recorded

TRACE_TEXT_CHARS = 200


@dataclass(frozen=True, slots=True)
class Turn:
    reply: Reply
    token: str
    elapsed_ms: int
    heard: str | None = None


@dataclass(frozen=True, slots=True)
class Unheard:
    """NotHeard's reply; the session is unchanged."""

    text: str
    token: str


class StaleTap(Exception):  # noqa: N818 - name fixed by the API contract
    """A tap carried a token that is no longer current; nothing ran."""


class Conversation:
    def __init__(
        self,
        lock: ModelLock,
        boot: str,
        tracer: Tracer,
        error_kind: Callable[[Exception], str] = lambda _error: "error",
    ) -> None:
        self._lock = lock
        self._boot = boot
        self._tracer = tracer
        self._error_kind = error_kind
        self._trace_text = False
        self._count = 0
        self._session = Session()

    def trace_text(self) -> None:
        """Opt in (BAKIKHATA_TRACE_TEXT): each turn record keeps its masked, capped message."""
        self._trace_text = True

    @property
    def token(self) -> str:
        return f"{self._boot}-{self._count}"

    @property
    def session(self) -> Session:
        return self._session

    def take(self, message: Message, shop: Shop, tap: str | None = None) -> Turn:
        with self._lock.hold(), self._tracer.request("messages") as span:
            began = time.perf_counter()
            with self._failing_as_one_record(span, "messages", began):
                if tap is not None and tap != self.token:
                    raise StaleTap
                reply = take_message(message, self._session, shop)
            record = replace(
                self._record("messages", reply, began, message.text), source=message.source
            )
            return self._advance(span, reply, record)

    def listen(self, audio: bytes, speech: SpeechToText, shop: Shop) -> Turn | Unheard:
        with self._lock.hold(), self._tracer.request("voice") as span:
            began = time.perf_counter()

            def bind(transcript: Transcript) -> Reply:
                message = Message(transcript.text, "voice", transcript.confidence)
                return take_message(message, self._session, shop)

            with self._failing_as_one_record(span, "voice", began):
                result = take_voice(audio, speech, bind)
            if isinstance(result, NotHeard):
                note_turn(span, TurnRecord("voice", "ask", _ms_since(began), turn=self.token))
                return Unheard(result.reply, self.token)
            heard = result.transcript.text
            record = replace(self._record("voice", result.reply, began, heard), source="voice")
            return self._advance(span, result.reply, record, heard)

    @contextmanager
    def _failing_as_one_record(
        self, span: Span, route: Literal["messages", "voice"], began: float
    ) -> Iterator[None]:
        """An error leaves this turn's one record; the error replies must not add another."""
        try:
            yield
        except Exception as error:
            note_turn(span, TurnRecord(route, self._error_kind(error), _ms_since(began)))
            mark_recorded(error)
            raise

    def _advance(
        self, span: Span, reply: Reply, record: TurnRecord, heard: str | None = None
    ) -> Turn:
        self._session = reply.session
        self._count += 1
        note_turn(span, replace(record, turn=self.token))
        return Turn(reply, self.token, record.elapsed_ms, heard)

    def _record(
        self, route: Literal["messages", "voice"], reply: Reply, began: float, text: str
    ) -> TurnRecord:
        shown = PHONE.sub("<phone>", text)[:TRACE_TEXT_CHARS] if self._trace_text else None
        return replace(_record(route, reply, began, len(text)), text=shown)


def _record(
    route: Literal["messages", "voice"], reply: Reply, began: float, text_chars: int
) -> TurnRecord:
    why = reply.why
    tier = why.tier.value if why.tier is not None else None
    return TurnRecord(
        route,
        reply.behaviour.value,
        _ms_since(began),
        tier,
        why.guards,
        why.customer_source,
        why.model_failure,
        text_chars,
        reply.label.intent.value if reply.label.intent else None,
        why.direction,
        why.amount_kind,
        awaiting_of(reply),
        why.wrote,
        why.answering,
    )


def _ms_since(began: float) -> int:
    return round((time.perf_counter() - began) * 1000)

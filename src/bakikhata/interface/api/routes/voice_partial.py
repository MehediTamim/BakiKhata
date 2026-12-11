"""POST /api/voice/partial: the transcript of the audio recorded so far.

It is not a turn: it has no Session, no khata and no trace record. The model lock is taken
without waiting, so a partial never runs beside the LLM or another partial; when
the models are busy the reply is `busy`, never a queue. It is outside the turn rate limit,
which the lock already makes one-at-a-time.
"""

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict
from starlette.concurrency import run_in_threadpool

from bakikhata.application.errors import ModelBusy, SpeechUnavailable
from bakikhata.application.ports import NoSpeech, SpeechToText
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.audio_body import read_audio
from bakikhata.interface.api.speech_slot import SpeechSlot
from bakikhata.interface.api.warm_up import NotReady, require_ready


class PartialOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    busy: bool


_BUSY = PartialOut(text="", busy=True)


def _transcribe(lock: ModelLock, engine: SpeechToText, audio: bytes) -> PartialOut:
    try:
        with lock.hold():
            heard = engine.transcribe(audio)
    except ModelBusy:
        return _BUSY
    return PartialOut(text="" if isinstance(heard, NoSpeech) else heard.text, busy=False)


def partial_routes(
    settings: Settings, lock: ModelLock, board: HealthBoard, speech: SpeechSlot
) -> APIRouter:
    router = APIRouter()

    @router.post("/api/voice/partial")
    async def post_partial(request: Request) -> PartialOut:
        audio = await read_audio(request, settings.max_audio_bytes)
        require_ready(board, "speech")
        engine = speech.get()
        if engine is None:
            raise NotReady("speech", board.readiness("speech"))
        try:
            return await run_in_threadpool(_transcribe, lock, engine, audio)
        except SpeechUnavailable as error:
            board.mark_offline("speech", str(error))
            raise

    return router

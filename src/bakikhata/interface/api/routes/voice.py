"""POST /api/voice: a raw audio body, one turn through the Conversation."""

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from bakikhata.application.errors import SpeechUnavailable
from bakikhata.application.session import Shop
from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.interface.api.audio_body import read_audio
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.reply_view import reply_out
from bakikhata.interface.api.schemas import ReplyOut
from bakikhata.interface.api.speech_slot import SpeechSlot
from bakikhata.interface.api.warm_up import NotReady, require_ready, require_warm


def voice_routes(
    shop: Shop, conversation: Conversation, board: HealthBoard, speech: SpeechSlot
) -> APIRouter:
    router = APIRouter()

    @router.post("/api/voice")
    async def post_voice(request: Request) -> ReplyOut:
        audio = await read_audio(request, shop.settings.max_audio_bytes)
        require_warm(board, "llm")
        require_ready(board, "speech")
        engine = speech.get()
        if engine is None:
            raise NotReady("speech", board.readiness("speech"))
        try:
            turn = await run_in_threadpool(conversation.listen, audio, engine, shop)
        except SpeechUnavailable as error:
            board.mark_offline("speech", str(error))
            raise
        return reply_out(turn)

    return router

"""POST /api/messages: typed text, a tap, or the mic's transcript, as one Conversation turn."""

from fastapi import APIRouter

from bakikhata.application.session import Message, Shop
from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.edge import clean_text
from bakikhata.interface.api.reply_view import reply_out
from bakikhata.interface.api.schemas import MessageIn, ReplyOut
from bakikhata.interface.api.warm_up import require_warm


def message_routes(shop: Shop, conversation: Conversation, board: HealthBoard) -> APIRouter:
    router = APIRouter()

    @router.post("/api/messages")
    def post_message(body: MessageIn) -> ReplyOut:
        text = clean_text(body.text, shop.settings.max_text_chars)
        require_warm(board, "llm")
        return reply_out(conversation.take(Message(text, body.source), shop, tap=body.turn))

    return router

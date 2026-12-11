"""The FastAPI app: seven routers, the page, the error replies and the warm-up thread."""

from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from fastapi import Depends, FastAPI

from bakikhata.application.ports import TraceRecord
from bakikhata.application.session import Shop
from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.errors import install_error_replies
from bakikhata.interface.api.routes.customers import customer_routes
from bakikhata.interface.api.routes.health import health_routes
from bakikhata.interface.api.routes.khata import khata_routes
from bakikhata.interface.api.routes.messages import message_routes
from bakikhata.interface.api.routes.traces import trace_routes
from bakikhata.interface.api.routes.voice import voice_routes
from bakikhata.interface.api.routes.voice_partial import partial_routes
from bakikhata.interface.api.speech_slot import SpeechSlot
from bakikhata.interface.api.startup import StartupReport
from bakikhata.interface.api.turns import TurnSink
from bakikhata.interface.api.warm_up import WarmStep, start_warm_up
from bakikhata.interface.web.pages import install_page


def _no_limit() -> None:
    return None


def _no_traces(_limit: int) -> Sequence[TraceRecord]:
    return ()


@dataclass(frozen=True, slots=True)
class AppParts:
    shop: Shop
    lock: ModelLock
    board: HealthBoard
    conversation: Conversation
    speech: SpeechSlot
    startup: StartupReport
    warm_steps: tuple[WarmStep, ...]
    sink: TurnSink
    limit: Callable[[], None] = field(default=_no_limit)  # raises RateLimited on the POST routes
    traces: Callable[[int], Sequence[TraceRecord]] = field(default=_no_traces)  # newest first


def create_app(parts: AppParts) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        start_warm_up(parts.warm_steps, parts.lock, parts.board)
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    install_error_replies(app, parts.sink)
    limited = [Depends(parts.limit)]
    shop, conversation, board = parts.shop, parts.conversation, parts.board
    app.include_router(message_routes(shop, conversation, board), dependencies=limited)
    app.include_router(voice_routes(shop, conversation, board, parts.speech), dependencies=limited)
    app.include_router(partial_routes(shop.settings, parts.lock, board, parts.speech))
    app.include_router(trace_routes(parts.traces))
    app.include_router(khata_routes(shop, parts.startup))
    app.include_router(customer_routes(shop))
    app.include_router(health_routes(board))
    install_page(app)
    return app

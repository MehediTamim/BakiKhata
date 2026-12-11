"""AppParts built from fakes, for the app tests."""

from collections.abc import Callable

from bakikhata.application.ports import IntentModel, KhataStore
from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.infrastructure.runtime.model_lock import ModelLock
from bakikhata.interface.api.app import AppParts
from bakikhata.interface.api.conversation import Conversation
from bakikhata.interface.api.speech_slot import SpeechSlot
from bakikhata.interface.api.startup import StartupReport
from bakikhata.interface.api.warm_up import COMPONENTS, WarmStep
from tests.application.shop_fixtures import make_shop
from tests.fakes.speech_to_text import FakeSpeech
from tests.fakes.tracer import RecordingTracer
from tests.fakes.turn_sink import RecordingSink


def make_parts(  # noqa: PLR0913 - a test kit: every part is optional
    model: IntentModel,
    *,
    store: KhataStore | None = None,
    steps: tuple[WarmStep, ...] = (),
    sink: RecordingSink | None = None,
    boot: str = "boot",
    limit: Callable[[], None] | None = None,
) -> AppParts:
    board = HealthBoard(COMPONENTS)
    board.mark_ready("speech")
    slot = SpeechSlot()
    slot.put(FakeSpeech())
    lock = ModelLock()
    out = sink if sink is not None else RecordingSink()
    return AppParts(
        shop=make_shop(model, store=store),
        lock=lock,
        board=board,
        conversation=Conversation(lock, boot, RecordingTracer()),
        speech=slot,
        startup=StartupReport(None, None),
        warm_steps=steps,
        sink=out,
        limit=limit if limit is not None else (lambda: None),
    )

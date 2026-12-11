"""Holds the speech engine once its warm-up step has loaded it."""

import threading

from bakikhata.application.ports import SpeechToText


class SpeechSlot:
    """Empty until the speech warm-up step fills it; safe across threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._speech: SpeechToText | None = None

    def put(self, speech: SpeechToText) -> None:
        with self._lock:
            self._speech = speech

    def get(self) -> SpeechToText | None:
        with self._lock:
            return self._speech

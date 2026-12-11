"""Errors the application raises across the store and model boundaries.
The interface maps each one to a Bangla reply; none carries ledger text."""

from typing import Literal

RejectReason = Literal["too_large", "too_long", "unreadable"]


class KhataWriteFailed(Exception):
    """An append did not reach the disk; the file is back to its old size."""


class KhataConflict(Exception):
    """The lines were sealed against an older tail; nothing was written. Reload and record again."""


class KhataReadFailed(Exception):
    """The khata file exists but the OS refused to read or repair it (permissions, a directory)."""


class KhataCorrupted(Exception):
    """The khata file cannot be trusted from this 1-based line on."""

    def __init__(self, line_number: int, reason: str) -> None:
        super().__init__(f"khata line {line_number}: {reason}")
        self.line_number = line_number
        self.reason = reason


class ModelBusy(Exception):
    """Another request holds the model lock; the caller should ask the shopkeeper to wait."""


class AudioRejected(Exception):
    """The recording itself is unusable; reply "আবার রেকর্ড করুন"."""

    def __init__(self, reason: RejectReason) -> None:
        super().__init__(f"audio rejected: {reason}")
        self.reason = reason


class SpeechUnavailable(Exception):
    """Whisper or ffmpeg cannot run; the voice lane is off and text still works."""


class ModelUnavailable(Exception):
    """The model cannot answer now; rules only, other inputs ask."""


class ModelTimedOut(Exception):
    """No reply within llm_timeout_s; the request asks instead of waiting."""


class ModelReplyInvalid(Exception):
    """The reply broke the schema; one retry with a changed prompt, then ask."""

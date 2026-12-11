"""Audio in, through the SpeechToText port, then take_message; silence asks to repeat.
AudioRejected and SpeechUnavailable are not caught here: the interface maps them."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

from bakikhata.application.ports import NoSpeech, SpeechToText, Transcript
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.replies import ask

R = TypeVar("R")


@dataclass(frozen=True, slots=True)
class Heard(Generic[R]):
    transcript: Transcript
    reply: R


@dataclass(frozen=True, slots=True)
class NotHeard:
    reply: str


def take_voice(
    audio: bytes, speech: SpeechToText, take_message: Callable[[Transcript], R]
) -> Heard[R] | NotHeard:
    heard = speech.transcribe(audio)
    if isinstance(heard, NoSpeech):
        return NotHeard(ask(AskField.REPEAT))
    return Heard(heard, take_message(heard))

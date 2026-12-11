"""A SpeechToText that replays a script and records the audio it was given.
An exception in the script is raised, as the real adapter raises it."""

from bakikhata.application.ports import NoSpeech, Transcript


class FakeSpeech:
    def __init__(self, *script: Transcript | NoSpeech | Exception) -> None:
        self._script = list(script)
        self.heard: list[bytes] = []

    def transcribe(self, audio: bytes) -> Transcript | NoSpeech:
        self.heard.append(audio)
        if not self._script:
            raise LookupError("FakeSpeech: no scripted reply left")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

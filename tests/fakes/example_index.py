"""An ExampleIndex that replays a script and records every call.
An Exception in the script is raised, as the real index raises it."""

from bakikhata.application.ports import Neighbour
from bakikhata.domain.conversation.intent import Intent


class FakeExampleIndex:
    def __init__(self, *script: tuple[Neighbour, ...] | Exception) -> None:
        self._script = list(script)
        self.calls: list[tuple[str, int]] = []

    def nearest(self, text: str, k: int) -> tuple[Neighbour, ...]:
        self.calls.append((text, k))
        if not self._script:
            raise AssertionError("unexpected index call")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def neighbour(
    intent: Intent, similarity: float, case_id: str = "tr-0001", group_id: str = "tr-g001"
) -> Neighbour:
    return Neighbour(case_id, group_id, intent, "x", "{}", similarity)

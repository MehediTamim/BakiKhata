"""In-memory KhataStore for use-case tests: same contract as the JSON-lines file.
It stores canonical texts, refuses stale or unreadable lines, and can fail on demand."""

from bakikhata.application.errors import KhataConflict, KhataWriteFailed
from bakikhata.application.ports import LoadedKhata
from bakikhata.domain.khata.chain import tail_hash
from bakikhata.domain.khata.entry import Line
from bakikhata.infrastructure.storage.khata_lines import decode, encode_all, verified


class InMemoryKhata:
    def __init__(self, *, fail_appends: bool = False, torn_tail_bytes: int = 0) -> None:
        self._texts: tuple[str, ...] = ()
        self._tail = tail_hash(())
        self._fail_appends = fail_appends
        self._torn_tail_bytes = torn_tail_bytes  # reported once, as the file moves it aside once

    def load(self) -> LoadedKhata:
        khata = verified(tuple(decode(text) for text in self._texts))
        torn, self._torn_tail_bytes = self._torn_tail_bytes, 0
        return LoadedKhata(khata, torn)

    def append(self, lines: tuple[Line, ...]) -> None:
        if not lines:
            return
        texts = encode_all(lines)
        if lines[0].prev_hash != self._tail:
            raise KhataConflict("the lines were sealed against an older tail")
        if self._fail_appends:
            raise KhataWriteFailed("disk full (fake)")
        self._texts = (*self._texts, *texts)
        self._tail = tail_hash(lines)

"""The InMemoryKhata knobs: a failing disk and a torn tail, for use-case failure tests.
The shared store contract runs against the fake in test_store_contract.py."""

import pytest

from bakikhata.application.errors import KhataWriteFailed
from bakikhata.domain.khata.khata import Khata
from tests.domain.khata.builders import credit
from tests.fakes.in_memory_khata import InMemoryKhata


def test_fail_appends_raises_and_stores_nothing() -> None:
    store = InMemoryKhata(fail_appends=True)
    _, lines = credit(Khata(), amount=5)
    with pytest.raises(KhataWriteFailed):
        store.append(lines)
    assert store.load().khata == Khata()


def test_torn_tail_is_reported_by_the_first_load_only() -> None:
    store = InMemoryKhata(torn_tail_bytes=11)
    assert store.load().torn_tail_bytes == 11
    assert store.load().torn_tail_bytes == 0

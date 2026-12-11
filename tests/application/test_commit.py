"""commit(): one write under the lock, dedup, a retry after a conflict, day boundary for undo."""

from datetime import datetime, timedelta
from threading import Lock

import pytest

from bakikhata.application.commit import AlreadyWritten, TargetGone, Written, commit
from bakikhata.application.errors import KhataWriteFailed
from bakikhata.application.ports import KhataStore, LoadedKhata
from bakikhata.domain.conversation.draft import ConfirmedDraft, Correction, Draft, Undo
from bakikhata.domain.khata.entry import Entry, EntryId, Line
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import (
    CREDIT,
    DHAKA,
    KARIM,
    NOON,
    confirmed_entry,
    make_shop,
    seeded,
)
from tests.fakes.in_memory_khata import InMemoryKhata


class RacingStore:
    """Another writer sneaks in one entry per draft id before each of the use case's appends."""

    def __init__(self, inner: InMemoryKhata, *rival_draft_ids: str) -> None:
        self.inner = inner
        self.lock: Lock | None = None
        self.load_locked: list[bool] = []
        self._rivals = list(rival_draft_ids)

    def load(self) -> LoadedKhata:
        if self.lock is not None:
            self.load_locked.append(self.lock.locked())
        return self.inner.load()

    def append(self, lines: tuple[Line, ...]) -> None:
        if self._rivals:
            rival = confirmed_entry(self._rivals.pop(0), (KARIM, CREDIT, 700, NOON))
            _, theirs = self.inner.load().khata.record(rival, DHAKA)
            self.inner.append(theirs)
        self.inner.append(lines)


def _entry_id(store: KhataStore, index: int = 0) -> EntryId:
    line = store.load().khata.lines[index]
    assert isinstance(line, Entry)
    return line.id


def _confirmed_undo(draft_id: str, target: EntryId, at: datetime) -> ConfirmedDraft:
    return ConfirmedDraft(Draft(draft_id, Undo(target), "undo", "text", at), at)


def test_commit_writes_once() -> None:
    shop = make_shop()
    result = commit(confirmed_entry("d1", (KARIM, CREDIT, 500, NOON)), shop)
    assert isinstance(result, Written)
    assert len(result.lines) == 1
    assert len(shop.store.load().khata.lines) == 1


def test_commit_same_draft_twice_is_already_written() -> None:
    shop = make_shop()
    confirmed = confirmed_entry("d1", (KARIM, CREDIT, 500, NOON))
    commit(confirmed, shop)
    assert isinstance(commit(confirmed, shop), AlreadyWritten)
    assert len(shop.store.load().khata.lines) == 1


def test_commit_retries_once_after_conflict() -> None:
    inner = InMemoryKhata()
    shop = make_shop(store=RacingStore(inner, "other"))
    result = commit(confirmed_entry("d1", (KARIM, CREDIT, 500, NOON)), shop)
    assert isinstance(result, Written)
    assert len(inner.load().khata.lines) == 2


def test_double_tap_dedups_after_conflict() -> None:
    inner = InMemoryKhata()
    shop = make_shop(store=RacingStore(inner, "d1"))
    result = commit(confirmed_entry("d1", (KARIM, CREDIT, 500, NOON)), shop)
    assert isinstance(result, AlreadyWritten)
    assert len(inner.load().khata.lines) == 1


def test_second_conflict_raises_write_failed() -> None:
    inner = InMemoryKhata()
    shop = make_shop(store=RacingStore(inner, "r1", "r2"))
    with pytest.raises(KhataWriteFailed):
        commit(confirmed_entry("d1", (KARIM, CREDIT, 500, NOON)), shop)


def test_write_failure_propagates_and_saves_nothing() -> None:
    store = InMemoryKhata(fail_appends=True)
    shop = make_shop(store=store)
    with pytest.raises(KhataWriteFailed):
        commit(confirmed_entry("d1", (KARIM, CREDIT, 500, NOON)), shop)
    assert store.load().khata.lines == ()


def test_undo_across_midnight_is_target_gone() -> None:
    late = datetime(2026, 12, 11, 23, 59, tzinfo=DHAKA)
    store = InMemoryKhata()
    seeded(store, (KARIM, CREDIT, 500, late))
    shop = make_shop(store=store)
    after_midnight = late + timedelta(seconds=90)
    result = commit(_confirmed_undo("u1", _entry_id(store), after_midnight), shop)
    assert isinstance(result, TargetGone)
    assert len(store.load().khata.lines) == 1


def test_reversed_in_between_is_target_gone() -> None:
    store = InMemoryKhata()
    seeded(store, (KARIM, CREDIT, 500, NOON))
    shop = make_shop(store=store)
    target = _entry_id(store)
    assert isinstance(commit(_confirmed_undo("u1", target, NOON), shop), Written)
    assert isinstance(commit(_confirmed_undo("u2", target, NOON), shop), TargetGone)


def test_double_tap_of_an_undo_is_already_written_not_gone() -> None:
    store = InMemoryKhata()
    seeded(store, (KARIM, CREDIT, 500, NOON))
    shop = make_shop(store=store)
    confirmed = _confirmed_undo("u1", _entry_id(store), NOON)
    commit(confirmed, shop)
    assert isinstance(commit(confirmed, shop), AlreadyWritten)


def test_correction_of_a_gone_target_writes_nothing() -> None:
    store = InMemoryKhata()
    shop = make_shop(store=store)
    draft = Draft("c1", Correction(EntryId("e000099"), Taka(600)), "fix", "text", NOON)
    assert isinstance(commit(ConfirmedDraft(draft, NOON), shop), TargetGone)
    assert store.load().khata.lines == ()


def test_commit_holds_the_write_lock() -> None:
    inner = InMemoryKhata()
    store = RacingStore(inner)
    shop = make_shop(store=store)
    store.lock = shop.write_lock
    commit(confirmed_entry("d1", (KARIM, CREDIT, 500, NOON)), shop)
    assert store.load_locked == [True]

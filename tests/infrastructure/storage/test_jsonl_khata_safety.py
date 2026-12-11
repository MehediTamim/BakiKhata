"""JsonlKhata safety seams: stale and concurrent appends, close errors, fd cleanup.
Only os.* syscalls are monkeypatched; the write seam stands in for a failing disk."""

import errno
import os
import threading
from pathlib import Path

import pytest

from bakikhata.application.errors import KhataConflict, KhataWriteFailed
from bakikhata.domain.khata.khata import Khata
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from tests.domain.khata.builders import credit


def test_concurrent_appends_keep_one_chain(tmp_path: Path) -> None:
    store = JsonlKhata(tmp_path / "khata.jsonl")
    loaded = store.load().khata
    gate = threading.Barrier(8)
    outcomes: list[str] = []

    def tap(index: int) -> None:
        lines = credit(loaded, f"d{index}")[1]
        gate.wait()
        try:
            store.append(lines)
            outcomes.append("saved")
        except KhataConflict:
            outcomes.append("conflict")

    threads = [threading.Thread(target=tap, args=(i,)) for i in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
    assert sorted(outcomes) == ["conflict"] * 7 + ["saved"]
    khata = store.load().khata
    assert len(khata.lines) == 1
    assert khata.verify_chain() is None


def test_failed_append_leaves_the_tail_for_a_retry(tmp_path: Path) -> None:
    calls: list[int] = []

    def fails_once(fd: int, data: bytes) -> int:
        calls.append(fd)
        if len(calls) == 1:
            raise OSError(errno.ENOSPC, "no space")
        return os.write(fd, data)

    store = JsonlKhata(tmp_path / "khata.jsonl", write=fails_once)
    lines = credit(store.load().khata)[1]
    with pytest.raises(KhataWriteFailed):
        store.append(lines)
    store.append(lines)
    assert store.load().khata.lines == lines


def test_close_error_after_fsync_still_counts_as_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The data is durable once fsync returns; a failed close must not make the shopkeeper
    # say it again and double the charge.
    real_close = os.close

    def failing_close(fd: int) -> None:
        real_close(fd)
        raise OSError(errno.EIO, "close failed")

    store = JsonlKhata(tmp_path / "khata.jsonl")
    lines = credit(Khata())[1]
    monkeypatch.setattr(os, "close", failing_close)
    store.append(lines)
    monkeypatch.undo()
    assert store.load().khata.lines == lines


def test_rollback_failure_is_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken_disk(fd: int, data: bytes) -> int:
        raise OSError(errno.EIO, "io error")

    def failing_truncate(fd: int, length: int) -> None:
        raise OSError(errno.EIO, "truncate failed")

    path = tmp_path / "khata.jsonl"
    first = credit(Khata())[1]
    JsonlKhata(path).append(first)  # an existing file is rolled back by truncating it
    monkeypatch.setattr(os, "ftruncate", failing_truncate)
    store = JsonlKhata(path, write=broken_disk)
    with pytest.raises(KhataWriteFailed, match="rollback failed; file may hold partial bytes"):
        store.append(credit(Khata(lines=first), "d2")[1])


@pytest.mark.parametrize("raised", [TypeError, KeyboardInterrupt])
def test_fd_is_closed_on_a_non_os_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raised: type[BaseException]
) -> None:
    real_open = os.open
    opened: list[int] = []

    def recording_open(path: str | os.PathLike[str], flags: int, mode: int = 0o777) -> int:
        fd = real_open(path, flags, mode)
        opened.append(fd)
        return fd

    def exploding_write(fd: int, data: bytes) -> int:
        raise raised

    monkeypatch.setattr(os, "open", recording_open)
    store = JsonlKhata(tmp_path / "khata.jsonl", write=exploding_write)
    with pytest.raises(raised):
        store.append(credit(Khata())[1])
    assert opened
    for fd in opened:
        with pytest.raises(OSError) as caught:
            os.fstat(fd)
        assert caught.value.errno == errno.EBADF


def test_unwritable_directory_after_load_raises_write_failed(tmp_path: Path) -> None:
    folder = tmp_path / "shop"
    folder.mkdir()
    store = JsonlKhata(folder / "khata.jsonl")
    lines = credit(store.load().khata)[1]
    folder.chmod(0o500)  # the file cannot be created; the tail check already passed
    try:
        with pytest.raises(KhataWriteFailed):
            store.append(lines)
    finally:
        folder.chmod(0o700)
    assert not (folder / "khata.jsonl").exists()

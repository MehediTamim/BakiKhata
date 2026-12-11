"""JsonlKhata durability seams: which fsyncs run, and that a rollback is itself durable.
Only os.* syscalls are monkeypatched; the write seam stands in for a failing disk."""

import errno
import os
import stat
from pathlib import Path

import pytest

from bakikhata.application.errors import KhataWriteFailed
from bakikhata.domain.khata.khata import Khata
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from tests.domain.khata.builders import credit


def _record_fsyncs(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    real_fsync = os.fsync
    is_dir: list[bool] = []

    def recording_fsync(fd: int) -> None:
        is_dir.append(stat.S_ISDIR(os.fstat(fd).st_mode))
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", recording_fsync)
    return is_dir


def test_new_file_fsyncs_its_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = JsonlKhata(tmp_path / "khata.jsonl")
    first = credit(Khata())[1]
    is_dir = _record_fsyncs(monkeypatch)
    store.append(first)
    assert is_dir == [False, True]
    is_dir.clear()
    store.append(credit(Khata(lines=first), "d2")[1])
    assert is_dir == [False]


def test_retry_after_dir_fsync_failure_syncs_the_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A new file left behind would make the retry skip the directory fsync and report saved.
    real_fsync = os.fsync
    is_dir: list[bool] = []
    failed: list[int] = []

    def first_dir_fsync_fails(fd: int) -> None:
        directory = stat.S_ISDIR(os.fstat(fd).st_mode)
        is_dir.append(directory)
        if directory and not failed:
            failed.append(fd)
            raise OSError(errno.EIO, "dir fsync failed")
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", first_dir_fsync_fails)
    path = tmp_path / "khata.jsonl"
    store = JsonlKhata(path)
    lines = credit(Khata())[1]
    with pytest.raises(KhataWriteFailed):
        store.append(lines)
    assert not path.exists()
    is_dir.clear()
    store.append(lines)
    assert True in is_dir
    assert store.load().khata.lines == lines


def test_new_file_unlink_failure_is_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken_disk(fd: int, data: bytes) -> int:
        raise OSError(errno.EIO, "io error")

    def failing_unlink(path: str | os.PathLike[str]) -> None:
        raise OSError(errno.EIO, "unlink failed")

    monkeypatch.setattr(os, "unlink", failing_unlink)
    store = JsonlKhata(tmp_path / "khata.jsonl", write=broken_disk)
    with pytest.raises(KhataWriteFailed, match="rollback failed; file may hold partial bytes"):
        store.append(credit(Khata())[1])


def test_rollback_truncate_is_fsynced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # An unsynced truncate can be undone by a crash, bringing back a line reported as not saved.
    path = tmp_path / "khata.jsonl"
    store = JsonlKhata(path)
    first = credit(Khata())[1]
    store.append(first)
    real_fsync, real_truncate = os.fsync, os.ftruncate
    calls: list[str] = []

    def recording_fsync(fd: int) -> None:
        calls.append("fsync")
        real_fsync(fd)

    def recording_truncate(fd: int, length: int) -> None:
        calls.append("truncate")
        real_truncate(fd, length)

    def broken_disk(fd: int, data: bytes) -> int:
        os.write(fd, data[:10])
        raise OSError(errno.EIO, "io error")

    monkeypatch.setattr(os, "fsync", recording_fsync)
    monkeypatch.setattr(os, "ftruncate", recording_truncate)
    with pytest.raises(KhataWriteFailed):
        JsonlKhata(path, write=broken_disk).append(credit(Khata(lines=first), "d2")[1])
    assert "truncate" in calls
    assert "fsync" in calls[calls.index("truncate") + 1 :]

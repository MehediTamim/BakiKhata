"""The khata as an append-only JSON-lines file: one canonical line per row, fsynced per append.
A torn tail moves to a .torn sidecar on load; a failed append truncates or removes its file.
The last load is kept in memory and served again while the file's inode, size and mtime match,
so a turn does not re-read and re-hash the whole file; any outside change forces a full read.
Limit: a same-size edit inside one filesystem timestamp tick (a few ms) shows only at the next
change or restart; startup and `make verify` always read the whole file."""

import contextlib
import os
import threading
from collections.abc import Callable
from pathlib import Path

from bakikhata.application.errors import (
    KhataConflict,
    KhataReadFailed,
    KhataWriteFailed,
)
from bakikhata.application.ports import LoadedKhata
from bakikhata.domain.khata.chain import tail_hash
from bakikhata.domain.khata.entry import Line
from bakikhata.domain.khata.khata import Khata
from bakikhata.infrastructure.storage.khata_lines import decode_rows, encode_all, verified

_APPEND = os.O_WRONLY | os.O_APPEND | os.O_CREAT
_ROLLBACK_FAILED = "rollback failed; file may hold partial bytes"
_Stamp = tuple[int, int, int]  # inode, size, mtime in ns


class JsonlKhata:
    def __init__(self, path: Path, write: Callable[[int, bytes], int] = os.write) -> None:
        self._path = path
        self._write = write  # a seam so tests can fill the disk without a full disk
        # One load or append at a time, so two requests sealed on the same khata cannot both land.
        self._lock = threading.Lock()
        self._tail: str | None = None  # the prev_hash the next line must carry; None before a load
        self._memory: Khata | None = None  # the khata as last read or written
        self._stamp: _Stamp | None = None  # the file as it was when memory was last right

    def load(self) -> LoadedKhata:
        with self._lock:
            if self._memory is not None and self._stamp == self._file_stamp():
                # a torn tail was reported by the read that moved it, so memory reports none
                return LoadedKhata(self._memory, 0)
            return self._load()

    def append(self, lines: tuple[Line, ...]) -> None:
        if not lines:
            return
        payload = "".join(f"{text}\n" for text in encode_all(lines)).encode()
        with self._lock:
            if self._tail is None:
                try:
                    self._load()
                except KhataReadFailed as error:  # append reports write failures
                    raise KhataWriteFailed(str(error)) from error
            if lines[0].prev_hash != self._tail:
                raise KhataConflict("the lines were sealed against an older tail")
            self._write_file(payload)
            self._tail = tail_hash(lines)
            if self._memory is not None:
                self._remember(Khata(lines=self._memory.lines + lines))

    def _load(self) -> LoadedKhata:
        stamp = self._file_stamp()  # taken before the read, so a write during it forces a re-read
        try:
            try:
                data = self._path.read_bytes()
            except FileNotFoundError:
                data = b""
            data, torn = self._split_torn_tail(data)
        except OSError as error:
            raise KhataReadFailed(str(error)) from error
        khata = verified(decode_rows(data))
        self._tail = tail_hash(khata.lines)
        self._memory, self._stamp = khata, stamp if torn == 0 else self._file_stamp()
        return LoadedKhata(khata, torn)

    def _remember(self, khata: Khata) -> None:
        self._memory, self._stamp = khata, self._file_stamp()

    def _file_stamp(self) -> _Stamp | None:
        try:
            info = self._path.stat()
        except OSError:  # a missing file reads as empty; a stat error re-reads next time
            return None
        return (info.st_ino, info.st_size, info.st_mtime_ns)

    def _write_file(self, payload: bytes) -> None:
        try:
            created = not self._path.exists()
            self._path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self._path, _APPEND, 0o600)
        except OSError as error:
            raise KhataWriteFailed(str(error)) from error
        try:
            self._write_durably(fd, payload, created=created)
        finally:
            # Closed on every path; once fsync returned the data is durable, so a close error
            # must not report a failure the shopkeeper would answer by saying it again.
            _close_quietly(fd)

    def _write_durably(self, fd: int, payload: bytes, *, created: bool) -> None:
        try:
            size_before = os.fstat(fd).st_size
        except OSError as error:  # nothing was written yet, so there is nothing to undo
            raise KhataWriteFailed(str(error)) from error
        try:
            view = memoryview(payload)
            while view:
                written = self._write(fd, bytes(view))
                if written <= 0:
                    raise OSError("write made no progress")
                view = view[written:]
            os.fsync(fd)
            if created:  # a new file is only durable once its directory entry is
                self._sync_parent()
        except OSError as error:
            undone = _undo(fd, self._path, size_before, created)
            raise KhataWriteFailed(str(error) if undone else _ROLLBACK_FAILED) from error

    def _sync_parent(self) -> None:
        dir_fd = os.open(self._path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            _close_quietly(dir_fd)  # the fsync result is the one that counts

    def _split_torn_tail(self, data: bytes) -> tuple[bytes, int]:
        keep = data.rfind(b"\n") + 1
        fragment = data[keep:]
        if not fragment:
            return data, 0
        # The sidecar is durable before the main file shrinks, so the bytes are never lost.
        with self._path.with_name(self._path.name + ".torn").open("ab") as sidecar:
            sidecar.write(fragment + b"\n")
            sidecar.flush()
            os.fsync(sidecar.fileno())
        os.truncate(self._path, keep)
        return data[:keep], len(fragment)


def _close_quietly(fd: int) -> None:
    with contextlib.suppress(OSError):
        os.close(fd)


def _undo(fd: int, path: Path, size_before: int, created: bool) -> bool:
    """Remove a file this append created, so a retry creates it and syncs the directory;
    else truncate back. False if the rollback itself failed."""
    try:
        if created:
            path.unlink()
        else:
            os.ftruncate(fd, size_before)
            os.fsync(fd)  # an unsynced truncate can be undone by a crash, reviving the line
    except OSError:
        return False
    return True

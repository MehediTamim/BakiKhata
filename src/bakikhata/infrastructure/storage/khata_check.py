"""A read-only look at a khata file for `bakikhata verify`: it never writes, truncates or
creates a sidecar, so a torn tail stays for the app to move on its next start."""

from dataclasses import dataclass
from pathlib import Path

from bakikhata.application.errors import KhataReadFailed
from bakikhata.infrastructure.storage.khata_lines import decode_rows, verified


@dataclass(frozen=True, slots=True)
class KhataCheck:
    lines: int
    torn_tail_bytes: int


def check_file(path: Path) -> KhataCheck:
    """KhataReadFailed if the OS refuses; KhataCorrupted(n, reason) as load() would raise."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return KhataCheck(0, 0)
    except OSError as error:
        raise KhataReadFailed(str(error)) from error
    keep = data.rfind(b"\n") + 1
    khata = verified(decode_rows(data[:keep]))
    return KhataCheck(len(khata.lines), len(data) - keep)

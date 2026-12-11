"""Peak resident memory of a process from /proc (Linux only; the target machine)."""

import re
from typing import Final

_VM_HWM: Final = re.compile(r"^VmHWM:\s+(\d+)\s+kB\s*$", re.MULTILINE)


class HardwareUnreadable(Exception):  # noqa: N818 - plain domain name, as in application/errors
    """The process status could not be read."""


def peak_rss_mb(status_text: str) -> float:
    found = _VM_HWM.search(status_text)
    if found is None:
        raise ValueError("no VmHWM line in the process status")
    return int(found.group(1)) / 1024


def read_status(pid: int) -> str:
    try:
        with open(f"/proc/{pid}/status", encoding="utf-8") as handle:
            return handle.read()
    except OSError as error:
        raise HardwareUnreadable(f"cannot read /proc/{pid}/status") from error

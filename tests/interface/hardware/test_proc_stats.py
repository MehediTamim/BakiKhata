"""/proc parsing for the hardware run."""

import os

import pytest

from bakikhata.interface.hardware.proc_stats import HardwareUnreadable, peak_rss_mb, read_status

STATUS = "Name:\tuvicorn\nVmPeak:\t 6000000 kB\nVmHWM:\t 5824000 kB\nVmRSS:\t 5000000 kB\n"


def test_peak_rss_parses_vmhwm_kb() -> None:
    assert peak_rss_mb(STATUS) == 5687.5


def test_missing_vmhwm_is_value_error() -> None:
    with pytest.raises(ValueError, match="VmHWM"):
        peak_rss_mb("Name:\tx\nVmRSS:\t 10 kB\n")


def test_read_status_of_this_process_has_vmhwm() -> None:
    assert peak_rss_mb(read_status(os.getpid())) > 0


def test_unreadable_pid_is_hardware_unreadable() -> None:
    with pytest.raises(HardwareUnreadable):
        read_status(2**22 + 12345)

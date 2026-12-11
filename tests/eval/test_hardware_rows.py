"""hardware.json validation and nearest-rank percentiles."""

import pytest
from eval.hardware_rows import summary


def _data(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "peak_rss_mb": 5000.0, "cold_start_s": 10.0, "sentences": 30, "threads": 6,
        "warm_ms": [float(v) for v in range(1, 101)],
    }  # fmt: skip
    return base | over


def test_summary_p50_p95_from_fixed_list() -> None:
    s = summary(_data())
    assert s["warm_p50_ms"] == 50.0
    assert s["warm_p95_ms"] == 95.0


def test_empty_warm_list_is_an_error() -> None:
    with pytest.raises(ValueError, match="warm_ms"):
        summary(_data(warm_ms=[]))


def test_non_number_field_is_an_error() -> None:
    with pytest.raises(ValueError, match="peak_rss_mb"):
        summary(_data(peak_rss_mb="big"))

"""Validate and summarise hardware.json. Stdlib only; p50 and p95 are
nearest-rank, as in the other reports."""

from collections.abc import Mapping

from eval.metrics import latency


def _number(data: Mapping[str, object], key: str) -> float:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"hardware.json: {key} is missing or not a number")
    return float(value)


def summary(data: Mapping[str, object]) -> dict[str, float]:
    warm = data.get("warm_ms")
    if not isinstance(warm, list) or not warm:
        raise ValueError("hardware.json: warm_ms is missing or empty")
    spread = latency([float(v) for v in warm])
    return {
        "peak_rss_mb": _number(data, "peak_rss_mb"),
        "cold_start_s": _number(data, "cold_start_s"),
        "warm_p50_ms": spread.p50,
        "warm_p95_ms": spread.p95,
        "sentences": _number(data, "sentences"),
        "threads": _number(data, "threads"),
    }

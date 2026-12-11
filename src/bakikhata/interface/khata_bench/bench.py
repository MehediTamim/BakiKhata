"""Time one khata load from the file against one from memory, plus one durable append."""

import statistics
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.chain import GENESIS, canonical, link
from bakikhata.domain.khata.entry import Entry, EntryId, EntryKind, Line, Tier
from bakikhata.domain.money import Taka
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata

SIZES = (1_000, 10_000, 50_000)
REPEATS = 5
_START = datetime(2026, 1, 1, 9, 0, tzinfo=timezone(timedelta(hours=6)))


def entries(count: int, first: int = 1, prev_hash: str = GENESIS) -> tuple[Line, ...]:
    """`count` chained credit and payment lines, numbered from `first`."""
    lines: list[Line] = []
    for number in range(first, first + count):
        line = Entry(
            id=EntryId(f"e{number:06d}"),
            at=_START + timedelta(minutes=number),
            customer=CustomerId(f"c{number % 50 + 1:02d}"),
            kind=EntryKind.PAYMENT if number % 3 == 0 else EntryKind.CREDIT,
            amount=Taka(100 + number % 900),
            draft_id=f"d{number}",
            raw_input="করিম ৫০০ টাকা বাকি নিল",
            source="text",
            reverses=None,
            confidence=0.9,
            tier=Tier.LLM,
            prev_hash=prev_hash,
        )
        lines.append(line)
        prev_hash = link(prev_hash, canonical(line))
    return tuple(lines)


def _median_ms(run: Callable[[], object]) -> float:
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        run()
        times.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(times), 3)


def measure(size: int, folder: Path) -> tuple[float, float, float]:
    """(read from file, read from memory, append one line) in ms, each a median of REPEATS."""
    path = folder / f"khata-{size}.jsonl"
    lines = entries(size)
    path.write_text("".join(canonical(line) + "\n" for line in lines), encoding="utf-8")
    from_file = _median_ms(lambda: JsonlKhata(path).load())
    store = JsonlKhata(path)
    store.load()
    from_memory = _median_ms(store.load)
    extra = iter(entries(REPEATS, size + 1, link(lines[-1].prev_hash, canonical(lines[-1]))))
    append = _median_ms(lambda: store.append((next(extra),)))
    return from_file, from_memory, append


def table(rows: dict[int, tuple[float, float, float]]) -> str:
    out = [
        "# Khata load: file against memory",
        "",
        f"Median of {REPEATS} runs per cell, in ms. Built by `make khata-bench`.",
        "A turn that ends in a write loads the khata twice: once for the message, once at yes.",
        "",
        "| lines | read from file | read from memory | append one line (fsync) |",
        "|---|---|---|---|",
    ]
    out += [f"| {n} | {f} | {m} | {a} |" for n, (f, m, a) in sorted(rows.items())]
    return "\n".join(out) + "\n"

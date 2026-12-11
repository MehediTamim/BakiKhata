"""The health board records each component's readiness across threads.
Warm-up runs in a background thread, so every call must be thread-safe."""

import threading

import pytest

from bakikhata.infrastructure.runtime.health import (
    ComponentHealth,
    HealthBoard,
    Readiness,
)


def test_board_starts_warming_and_records_offline_hint() -> None:
    board = HealthBoard(("asr", "llm", "khata"))
    assert all(c.readiness is Readiness.WARMING for c in board.snapshot())

    board.mark_offline("llm", "ollama pull qwen3:4b-instruct")
    board.mark_ready("asr")

    snap = board.snapshot()
    assert [c.name for c in snap] == ["asr", "llm", "khata"]
    assert snap[1] == ComponentHealth("llm", Readiness.OFFLINE, "ollama pull qwen3:4b-instruct")
    assert board.readiness("asr") is Readiness.READY
    assert snap[0].hint is None


def test_board_rejects_unknown_component() -> None:
    board = HealthBoard(("asr",))
    with pytest.raises(KeyError):
        board.mark_ready("nope")
    with pytest.raises(KeyError):
        board.mark_offline("nope", "x")
    with pytest.raises(KeyError):
        board.readiness("nope")


def test_concurrent_updates_each_land_on_their_own_name() -> None:
    names = tuple(f"c{i}" for i in range(8))
    board = HealthBoard(names)
    gate = threading.Barrier(len(names))

    def hammer(index: int) -> None:
        gate.wait()
        for step in range(200):
            # Even threads end ready, odd threads end offline: the last step decides.
            if (index + step) % 2:
                board.mark_ready(names[index])
            else:
                board.mark_offline(names[index], f"hint {index}")
            board.snapshot()

    threads = [threading.Thread(target=hammer, args=(i,)) for i in range(len(names))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)

    expected = tuple(
        ComponentHealth(n, Readiness.READY, None)
        if i % 2 == 0
        else ComponentHealth(n, Readiness.OFFLINE, f"hint {i}")
        for i, n in enumerate(names)
    )
    assert board.snapshot() == expected

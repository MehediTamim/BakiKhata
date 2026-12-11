"""Marker-driven design note: no figure by hand."""

from pathlib import Path

import pytest
from eval.fill_note import MARKER, MissingNumber, check, fill

NUMBERS = {"heldout.exact_entry": "3/3 (100.0%)", "cascade.p50_ms": "412"}


def _note(results: str, outside: str = "") -> str:
    return f"# Note\n\n{outside}\n## Results\n\n{results}\n\n## Next\n\nlater\n"


def test_fill_replaces_marker_value() -> None:
    text = _note("exact <!-- num:cascade.p50_ms -->old<!-- /num --> ms")
    assert "<!-- num:cascade.p50_ms -->412<!-- /num --> ms" in fill(text, NUMBERS)


def test_missing_number_raises() -> None:
    with pytest.raises(MissingNumber, match=r"heldout\.nope"):
        fill(_note("<!-- num:heldout.nope --><!-- /num -->"), NUMBERS)


def test_bare_number_in_results_fails_check() -> None:
    problems = check(_note("accuracy is 91.2% on held-out"), NUMBERS)
    assert any("bare figure" in p for p in problems)
    assert any("4/9" in p or "k/n" in p for p in check(_note("got 4/9 right"), NUMBERS))


def test_stale_value_fails_check() -> None:
    text = _note("<!-- num:cascade.p50_ms -->999<!-- /num --> ms")
    assert any("stale" in p and "cascade.p50_ms" in p for p in check(text, NUMBERS))


def test_unknown_key_fails_check() -> None:
    assert any("unknown" in p for p in check(_note("<!-- num:x.y -->1<!-- /num -->"), NUMBERS))


def test_number_outside_results_is_exempt() -> None:
    assert (
        check(
            _note("<!-- num:cascade.p50_ms -->412<!-- /num --> ms", "Ryzen 6 threads, 22 GB"),
            NUMBERS,
        )
        == []
    )


def test_dev_results_block_is_exempt() -> None:
    block = "<!-- dev-results -->\n| rules | 82/451 (18.2%) |\n<!-- /dev-results -->"
    assert check(_note(block), NUMBERS) == []


def test_filled_marker_passes_check() -> None:
    text = fill(_note("<!-- num:heldout.exact_entry --><!-- /num -->"), NUMBERS)
    assert check(text, NUMBERS) == []


def test_fill_is_idempotent() -> None:
    text = _note("<!-- num:cascade.p50_ms --><!-- /num --> ms")
    once = fill(text, NUMBERS)
    assert fill(once, NUMBERS) == once


def test_real_design_note_has_no_bare_figure_in_results() -> None:
    text = (Path(__file__).resolve().parents[2] / "design-note.md").read_text("utf-8")
    keys = {m.group(1): m.group(2) for m in MARKER.finditer(text)}
    assert keys
    assert check(text, keys) == []

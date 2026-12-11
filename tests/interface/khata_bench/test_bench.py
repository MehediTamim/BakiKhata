"""The khata benchmark builds a valid chain and reports one row per size."""

from pathlib import Path

from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from bakikhata.interface.khata_bench.bench import entries, measure, table


def test_built_lines_form_a_valid_chain(tmp_path: Path) -> None:
    store = JsonlKhata(tmp_path / "khata.jsonl")
    store.append(entries(20))
    assert len(JsonlKhata(tmp_path / "khata.jsonl").load().khata.lines) == 20


def test_measure_leaves_the_appended_lines_readable(tmp_path: Path) -> None:
    from_file, from_memory, append = measure(30, tmp_path)
    assert min(from_file, from_memory, append) >= 0
    assert len(JsonlKhata(tmp_path / "khata-30.jsonl").load().khata.lines) == 35


def test_table_has_one_row_per_size() -> None:
    text = table({1000: (40.0, 0.01, 2.0), 10: (1.0, 0.01, 2.0)})
    assert "| 10 | 1.0 | 0.01 | 2.0 |" in text
    assert text.index("| 10 |") < text.index("| 1000 |")

"""The 200-line limit also binds the test files (engineering standards, section 3)."""

from pathlib import Path

from tests.architecture_rules import find_test_violations

REAL_TESTS = Path(__file__).parent


def test_real_tests_obey_the_length_limit() -> None:
    assert find_test_violations(REAL_TESTS) == []


def test_flags_a_test_file_over_the_limit(tmp_path: Path) -> None:
    (tmp_path / "test_long.py").write_text("x = 1\n" * 201)
    (tmp_path / "test_short.py").write_text("x = 1\n" * 200)
    assert [(v.path.name, v.rule) for v in find_test_violations(tmp_path)] == [
        ("test_long.py", "length")
    ]


def test_scans_nested_test_folders(tmp_path: Path) -> None:
    (tmp_path / "domain").mkdir()
    (tmp_path / "domain" / "test_long.py").write_text("x = 1\n" * 201)
    assert len(find_test_violations(tmp_path)) == 1

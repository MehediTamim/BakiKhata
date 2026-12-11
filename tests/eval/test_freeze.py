"""Freeze manifest: any edit to a frozen file is caught."""

import json
from pathlib import Path

import pytest

from eval import freeze

NAMES = ("a.md", "sub/b.py", "c.py")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "sub").mkdir()
    for name in NAMES:
        (tmp_path / name).write_text(f"content of {name}\n", encoding="utf-8")
    return tmp_path


def test_digest_is_stable(repo: Path) -> None:
    assert freeze.digest(repo, NAMES) == freeze.digest(repo, NAMES)
    assert set(freeze.digest(repo, NAMES)) == set(NAMES)


def test_check_passes_when_unchanged(repo: Path) -> None:
    manifest = repo / "freeze.json"
    freeze.write(repo, manifest, NAMES)
    assert freeze.check(repo, manifest, NAMES) == []


def test_edit_fails_check_and_names_the_file(repo: Path) -> None:
    manifest = repo / "freeze.json"
    freeze.write(repo, manifest, NAMES)
    (repo / "sub/b.py").write_text("content of sub/b.py \n", encoding="utf-8")
    assert freeze.check(repo, manifest, NAMES) == ["sub/b.py"]


def test_missing_file_is_an_error_not_a_pass(repo: Path) -> None:
    manifest = repo / "freeze.json"
    freeze.write(repo, manifest, NAMES)
    (repo / "c.py").unlink()
    with pytest.raises(FileNotFoundError):
        freeze.check(repo, manifest, NAMES)


def test_manifest_is_sorted_json(repo: Path) -> None:
    manifest = repo / "freeze.json"
    freeze.write(repo, manifest, NAMES)
    text = manifest.read_text(encoding="utf-8")
    assert text.endswith("}\n")
    assert list(json.loads(text)) == sorted(NAMES)


def test_real_frozen_files_exist() -> None:
    root = Path(__file__).resolve().parents[2]
    assert set(freeze.digest(root)) == set(freeze.FROZEN)

"""Architecture gate: layer rule, 200-line file limit and banned module names.
Each bad case builds a tiny `bakikhata` tree so the rule is proven, not assumed."""

from pathlib import Path

import pytest

from tests.architecture_rules import LAYERS, find_eval_violations, find_violations

REAL_ROOT = Path(__file__).parents[1] / "src" / "bakikhata"
REAL_EVAL_ROOT = Path(__file__).parents[1] / "eval"


def make_tree(tmp_path: Path, files: dict[str, str], name: str = "bakikhata") -> Path:
    root = tmp_path / name
    root.mkdir()
    (root / "__init__.py").write_text("")
    for relative, source in files.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        for ancestor in Path(relative).parents:
            (root / ancestor / "__init__.py").touch()
        target.write_text(source)
    return root


def test_real_package_has_the_four_layers() -> None:
    assert all((REAL_ROOT / layer / "__init__.py").is_file() for layer in LAYERS)


def test_real_package_has_no_violations() -> None:
    assert find_violations(REAL_ROOT) == []


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("domain/x.py", "import httpx"),
        ("domain/x.py", "from bakikhata.application import y"),
        ("domain/khata/x.py", "from ...interface import y"),
        (
            "domain/x.py",
            "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import fastapi",
        ),
        ("domain/x.py", "def f() -> None:\n    import httpx"),
        ("application/x.py", "import httpx"),
        ("application/x.py", "from bakikhata.infrastructure import y"),
        ("infrastructure/x.py", "from bakikhata.interface import y"),
        ("infrastructure/x.py", "from bakikhata import interface"),
        ("infrastructure/x.py", "from .. import interface"),
        ("domain/x.py", "from .. import interface"),
        ("domain/x.py", "from ... import y"),
        ("domain/x.py", "import os"),
        ("domain/x.py", "import zoneinfo"),
        ("domain/x.py", "import socket"),
        ("__init__.py", "from bakikhata import interface"),
        ("__init__.py", "import httpx"),
    ],
    ids=[
        "domain-third-party",
        "domain-up-layer",
        "domain-relative-climb",
        "domain-type-checking",
        "domain-function-import",
        "application-sdk",
        "application-infra",
        "infra-interface",
        "infra-bare-root-interface",
        "infra-relative-bare-root-interface",
        "domain-relative-bare-root-interface",
        "relative-beyond-package-root",
        "domain-os",
        "domain-zoneinfo",
        "domain-socket",
        "root-init-imports-interface",
        "root-init-third-party",
    ],
)
def test_flags_forbidden_import(tmp_path: Path, path: str, source: str) -> None:
    root = make_tree(tmp_path, {path: source})
    assert [v.rule for v in find_violations(root)] == ["layer"]


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("domain/x.py", "import json\nfrom bakikhata.domain.money import Taka\nfrom . import y"),
        ("application/x.py", "from bakikhata.domain import y"),
        ("application/x.py", "from bakikhata import domain"),
        ("domain/x.py", "import re, json, hashlib, unicodedata"),
        ("domain/x.py", "from datetime import datetime, timezone"),
        ("application/x.py", "import os, socket"),
        ("__init__.py", "import sys"),
        ("infrastructure/x.py", "import httpx\nfrom bakikhata.application import y"),
        ("interface/x.py", "import fastapi\nfrom bakikhata.infrastructure import y"),
    ],
    ids=[
        "domain-stdlib-and-self",
        "application-domain",
        "application-bare-root-domain",
        "domain-pure-stdlib",
        "domain-datetime-types",
        "application-plain-stdlib",
        "root-init-stdlib",
        "infra-sdk",
        "interface-anything",
    ],
)
def test_allows_permitted_import(tmp_path: Path, path: str, source: str) -> None:
    assert find_violations(make_tree(tmp_path, {path: source})) == []


def test_flags_file_over_200_lines(tmp_path: Path) -> None:
    root = make_tree(tmp_path, {"domain/x.py": "x = 1\n" * 201})
    assert [v.rule for v in find_violations(root)] == ["length"]


def test_allows_file_of_exactly_200_lines(tmp_path: Path) -> None:
    assert find_violations(make_tree(tmp_path, {"domain/x.py": "x = 1\n" * 200})) == []


@pytest.mark.parametrize(
    "path",
    [
        "domain/utils.py",
        "application/order_service.py",
        "infrastructure/helpers/__init__.py",
        "domain/service.py",
        "application/services/__init__.py",
    ],
)
def test_flags_banned_name(tmp_path: Path, path: str) -> None:
    assert "name" in [v.rule for v in find_violations(make_tree(tmp_path, {path: ""}))]


@pytest.mark.parametrize(
    "source",
    [
        'x = open("f")',
        "datetime.now()",
        "date.today()",
        '__import__("os")',
        "dt.utcnow()",
        "importlib.import_module('x')",
        "print(1)",
        "eval('1')",
    ],
    ids=["open", "now", "today", "dunder-import", "utcnow", "import-module", "print", "eval"],
)
def test_flags_impure_call_in_domain(tmp_path: Path, source: str) -> None:
    root = make_tree(tmp_path, {"domain/x.py": source})
    assert [v.rule for v in find_violations(root)] == ["purity"]


def test_impure_call_is_allowed_outside_domain(tmp_path: Path) -> None:
    root = make_tree(tmp_path, {"infrastructure/x.py": "datetime.now()\nopen('f')"})
    assert find_violations(root) == []


@pytest.mark.parametrize("path", ["wiring.py", "shared/__init__.py"])
def test_flags_module_outside_the_four_layers(tmp_path: Path, path: str) -> None:
    root = make_tree(tmp_path, {path: ""})
    assert [(v.rule, v.detail) for v in find_violations(root)] == [
        ("layer", "module outside the four layers")
    ]


def test_real_eval_package_has_no_violations() -> None:
    assert find_eval_violations(REAL_EVAL_ROOT) == []


@pytest.mark.parametrize(
    "source",
    ["import bakikhata", "from bakikhata.domain import y", "import httpx"],
    ids=["eval-imports-package", "eval-imports-domain", "eval-third-party"],
)
def test_flags_forbidden_import_in_eval(tmp_path: Path, source: str) -> None:
    root = make_tree(tmp_path, {"run.py": source}, name="eval")
    assert [v.rule for v in find_eval_violations(root)] == ["layer"]


def test_allows_stdlib_and_self_in_eval(tmp_path: Path) -> None:
    root = make_tree(
        tmp_path, {"run.py": "import json\nfrom eval.schema import y\nfrom . import z"}, name="eval"
    )
    assert find_eval_violations(root) == []


def test_eval_files_obey_length_and_names(tmp_path: Path) -> None:
    root = make_tree(tmp_path, {"utils.py": "x = 1\n" * 201}, name="eval")
    assert sorted(v.rule for v in find_eval_violations(root)) == ["length", "name"]

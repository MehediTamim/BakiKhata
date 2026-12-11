"""Rules behind tests/test_architecture.py: layer imports, file length, banned names.
Pure static analysis with ast; it never imports the code it checks."""

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

from tests.architecture_purity import DOMAIN_STDLIB, impure_calls

PACKAGE = "bakikhata"
LAYERS: tuple[str, ...] = ("domain", "application", "infrastructure", "interface")
BANNED_NAMES: frozenset[str] = frozenset(
    {
        "utils",
        "helpers",
        "common",
        "misc",
        "manager",
        "processor",
        "handler",
        "data",
        "info",
        "service",
        "services",
    }
)
MAX_LINES: int = 200
BEYOND_ROOT = "<beyond package root>"

_EVERYTHING = frozenset({*LAYERS, "root", "stdlib", "third_party"})
_ALLOWED: dict[str, frozenset[str]] = {
    "root": frozenset({"stdlib"}),
    "eval": frozenset({"root", "stdlib"}),
    "domain": frozenset({"domain", "pure_stdlib"}),
    "application": frozenset({"application", "domain", "stdlib"}),
    "infrastructure": _EVERYTHING - {"interface"},
    "interface": _EVERYTHING,
}


@dataclass(frozen=True, slots=True)
class Violation:
    path: Path
    rule: str
    detail: str


def _module_parts(package: str, relative: Path) -> list[str]:
    """Dotted parts of the module a file defines, including `__init__` and the module stem."""
    return [package, *relative.with_suffix("").parts]


def _resolve(node: ast.ImportFrom, parts: list[str]) -> list[str]:
    """Absolute names a `from` import reaches; bare package name expands to names."""
    if node.level >= len(parts):
        return [BEYOND_ROOT]
    base = parts[: -node.level] if node.level else []
    module = ".".join([*base, *([node.module] if node.module else [])])
    if module == parts[0]:
        return [f"{module}.{alias.name}" for alias in node.names]
    return [module]


def _imports(tree: ast.AST, parts: list[str]) -> list[str]:
    """Absolute names imported anywhere, including TYPE_CHECKING blocks and function bodies."""
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            found.extend(_resolve(node, parts))
    return found


def _classify(layer: str, module: str, package: str) -> str:
    if module == BEYOND_ROOT:
        return "beyond_root"
    top, _, rest = module.partition(".")
    if top == package:
        sub = rest.partition(".")[0]
        return sub if sub in LAYERS else "root"
    if top not in sys.stdlib_module_names:
        return "third_party"
    return "pure_stdlib" if layer == "domain" and top in DOMAIN_STDLIB else "stdlib"


def _layer_violations(path: Path, layer: str, tree: ast.AST, parts: list[str]) -> list[Violation]:
    allowed = _ALLOWED[layer]
    return [
        Violation(path, "layer", _layer_detail(layer, module, kind))
        for module in _imports(tree, parts)
        if (kind := _classify(layer, module, parts[0])) not in allowed
    ]


def _layer_detail(layer: str, module: str, kind: str) -> str:
    if kind == "beyond_root":
        return "relative import beyond package root"
    return f"{layer} must not import {module} ({kind})"


def _length_violation(path: Path, text: str) -> list[Violation]:
    lines = len(text.splitlines())
    if lines <= MAX_LINES:
        return []
    return [Violation(path, "length", f"{lines} lines, limit {MAX_LINES}")]


def _name_violations(path: Path, relative: Path) -> list[Violation]:
    stems = [part.removesuffix(".py") for part in relative.parts]
    return [
        Violation(path, "name", f"banned module name {stem}")
        for stem in stems
        if stem in BANNED_NAMES or stem.endswith("_service")
    ]


def _package_layer(relative: Path) -> str | None:
    if relative == Path("__init__.py"):
        return "root"
    return relative.parts[0] if relative.parts[0] in LAYERS else None


def _import_violations(path: Path, layer: str | None, parts: list[str]) -> list[Violation]:
    if layer is None:
        return [Violation(path, "layer", "module outside the four layers")]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = _layer_violations(path, layer, tree, parts)
    if layer == "domain":
        found += [Violation(path, "purity", detail) for detail in impure_calls(tree)]
    return found


def find_violations(package_root: Path) -> list[Violation]:
    """Check every .py file under the folder named `bakikhata`."""
    violations: list[Violation] = []
    for path in sorted(package_root.rglob("*.py")):
        relative = path.relative_to(package_root)
        violations += _length_violation(path, path.read_text(encoding="utf-8"))
        violations += _name_violations(path, relative)
        parts = _module_parts(package_root.name, relative)
        violations += _import_violations(path, _package_layer(relative), parts)
    return violations


def find_eval_violations(eval_root: Path) -> list[Violation]:
    """Eval is stdlib-only and must never import bakikhata; limits and names still apply."""
    violations: list[Violation] = []
    for path in sorted(eval_root.rglob("*.py")):
        relative = path.relative_to(eval_root)
        text = path.read_text(encoding="utf-8")
        violations += _length_violation(path, text)
        violations += _name_violations(path, relative)
        parts = _module_parts(eval_root.name, relative)
        violations += _layer_violations(path, "eval", ast.parse(text), parts)
    return violations


def find_test_violations(tests_root: Path) -> list[Violation]:
    """Test files obey the same length limit as the code they test."""
    violations: list[Violation] = []
    for path in sorted(tests_root.rglob("*.py")):
        violations += _length_violation(path, path.read_text(encoding="utf-8"))
    return violations

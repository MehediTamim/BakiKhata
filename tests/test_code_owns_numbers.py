"""Code owns every number: application/ never builds a Taka and never reads the model's amount_text.
Static ast scan over src/bakikhata/application; each rule is proved on a planted bad snippet."""

import ast
from pathlib import Path

import pytest

APPLICATION = Path(__file__).parents[1] / "src" / "bakikhata" / "application"


def _taka_names(tree: ast.Module) -> set[str]:
    """Every local name bound to Taka: the name, `import ... as`, and `X = Taka`."""
    names = {"Taka"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names |= {a.asname for a in node.names if a.name == "Taka" and a.asname}
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Name | ast.Attribute):
            value = node.value
            bound = value.id if isinstance(value, ast.Name) else value.attr
            if bound in names:
                names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    return names


def _builds(func: ast.expr, names: set[str]) -> bool:
    if isinstance(func, ast.Name):
        return func.id in names
    if isinstance(func, ast.Attribute):
        return func.attr == "Taka" or func.attr in ("__new__", "__class__")
    # type(x)(...) can build a Taka without naming it.
    return isinstance(func, ast.Call) and isinstance(func.func, ast.Name) and func.func.id == "type"


def taka_builds(source: str) -> list[int]:
    tree = ast.parse(source)
    names = _taka_names(tree)
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and _builds(node.func, names)
    ]


def _is_amount_text(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute):
        return node.attr == "amount_text"
    return isinstance(node, ast.Constant) and node.value == "amount_text"


def amount_text_reads(source: str) -> list[int]:
    """Attribute reads, and the field name as a string (getattr, keyword-style lookups)."""
    return [
        n.lineno for n in ast.walk(ast.parse(source)) if _is_amount_text(n) and hasattr(n, "lineno")
    ]


def _sources() -> list[tuple[Path, str]]:
    return [(path, path.read_text(encoding="utf-8")) for path in sorted(APPLICATION.rglob("*.py"))]


@pytest.mark.parametrize(
    "source",
    [
        "from m import Taka\nTaka(0)",
        "from m import Taka as T\nT(5)",
        "import m\nm.Taka(5)",
        "from m import Taka\nZero = Taka\nZero(0)",
        "def f(x):\n    return type(x)(0)",
        "def f(x):\n    return x.__class__(0)",
    ],
    ids=["direct", "import-alias", "attribute", "assigned-alias", "type-of", "dunder-class"],
)
def test_rule_catches_a_planted_taka_build(source: str) -> None:
    assert taka_builds(source) != []


@pytest.mark.parametrize(
    "source",
    [
        "from m import Taka\ndef f(a: Taka) -> bool:\n    return a.value == 0",
        "from m import Taka\nisinstance(x, Taka)",
        "Other(5)",
    ],
    ids=["compare-value", "isinstance", "other-call"],
)
def test_rule_ignores_references_that_do_not_build(source: str) -> None:
    assert taka_builds(source) == []


@pytest.mark.parametrize(
    "source",
    ["x = proposal.amount_text", 'getattr(proposal, "amount_text")', "f(proposal.amount_text)"],
    ids=["read", "getattr", "argument"],
)
def test_rule_catches_a_planted_amount_text_read(source: str) -> None:
    assert amount_text_reads(source) != []


def test_rule_ignores_other_attributes() -> None:
    assert amount_text_reads("x = proposal.customer_text") == []


def test_application_never_builds_taka() -> None:
    found = [f"{p.name}:{n}" for p, s in _sources() for n in taka_builds(s)]
    assert found == []


def test_application_never_reads_amount_text() -> None:
    found = [f"{p.name}:{n}" for p, s in _sources() for n in amount_text_reads(s)]
    assert found == []

"""Mint gate: only domain/conversation/dialogue.py may call ConfirmedDraft(...) in src/.
Static ast scan: aliases, attribute calls and reflective construction (type(x)(...)) are caught."""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).parents[1] / "src"
MINT = SRC / "bakikhata" / "domain" / "conversation" / "dialogue.py"
TYPE_NAME = "ConfirmedDraft"


def _aliases(tree: ast.Module) -> set[str]:
    """Every local name bound to the type: the name, `import ... as`, and `X = ConfirmedDraft`."""
    names = {TYPE_NAME}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names |= {a.asname for a in node.names if a.name == TYPE_NAME and a.asname}
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Name | ast.Attribute):
            value = node.value
            bound = value.id if isinstance(value, ast.Name) else value.attr
            if bound in names:
                names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    return names


def _names_the_type(func: ast.expr, names: set[str]) -> bool:
    if isinstance(func, ast.Name):
        return func.id in names
    return isinstance(func, ast.Attribute) and func.attr == TYPE_NAME


def _reflective(func: ast.expr) -> bool:
    """type(x)(...), x.__class__(...) and X.__new__(...) can build any class, ConfirmedDraft too.

    No shape is exempt: a class that wants its own kind names itself, as Taka does.
    """
    if isinstance(func, ast.Attribute) and func.attr in ("__new__", "__class__"):
        return True
    return isinstance(func, ast.Call) and isinstance(func.func, ast.Name) and func.func.id == "type"


def mint_lines(source: str) -> list[int]:
    """Lines that call the type directly, through an alias, as an attribute or reflectively."""
    tree = ast.parse(source)
    names = _aliases(tree)
    return [
        call.lineno
        for call in ast.walk(tree)
        if isinstance(call, ast.Call)
        and (_names_the_type(call.func, names) or _reflective(call.func))
    ]


@pytest.mark.parametrize(
    "source",
    [
        "from x import ConfirmedDraft\nConfirmedDraft(d, t)",
        "from x import ConfirmedDraft as CD\nCD(d, t)",
        "from x import draft\ndraft.ConfirmedDraft(d, t)",
        "import x.draft as m\nm.ConfirmedDraft(d, t)",
        "from x import ConfirmedDraft\nCD = ConfirmedDraft\nCD(d, t)",
    ],
    ids=["direct", "import-alias", "attribute", "module-alias", "assigned-alias"],
)
def test_detects_every_way_to_call_the_type(source: str) -> None:
    assert mint_lines(source) != []


@pytest.mark.parametrize(
    "source",
    [
        "from x import ConfirmedDraft\ndef f(c: ConfirmedDraft) -> None: ...",
        "from x import ConfirmedDraft\nisinstance(c, ConfirmedDraft)",
        "Other(d, t)",
    ],
    ids=["annotation", "isinstance", "other-call"],
)
def test_ignores_references_that_do_not_construct(source: str) -> None:
    assert mint_lines(source) == []


@pytest.mark.parametrize(
    "source",
    [
        "type(confirmed)(other, t)",
        "confirmed.__class__(other, t)",
        "ConfirmedDraft.__new__(ConfirmedDraft)",
        "object.__new__(cls)",
        "class Taka:\n    def f(self, o):\n        return type(o)(1)",
        "class ConfirmedDraft:\n    def f(self):\n        return type(self)(d, t)",
        "class ConfirmedDraft:\n    def f(self):\n        return self.__class__(d, t)",
        "def f(self):\n    return type(self)(1)",
    ],
    ids=[
        "type-of-value",
        "dunder-class",
        "dunder-new",
        "object-new",
        "type-of-other-in-class",
        "type-self-in-confirmed",
        "class-self-in-confirmed",
        "type-self-outside-class",
    ],
)
def test_detects_reflective_construction(source: str) -> None:
    assert mint_lines(source) != []


@pytest.mark.parametrize(
    "source",
    [
        "class Taka:\n    def add(self):\n        return type(self)(1)",
        "class Taka:\n    def add(self):\n        return self.__class__(1)",
    ],
    ids=["type-self-in-other-class", "class-self-in-other-class"],
)
def test_detects_a_class_building_its_own_kind_by_reflection(source: str) -> None:
    assert mint_lines(source) != []


def test_ignores_a_type_that_is_not_called() -> None:
    assert mint_lines("type(x)") == []


def test_only_dialogue_constructs_confirmed_draft() -> None:
    minters = {
        path: lines
        for path in sorted(SRC.rglob("*.py"))
        if (lines := mint_lines(path.read_text(encoding="utf-8")))
    }
    assert list(minters) == [MINT]
    assert len(minters[MINT]) == 1, "ConfirmedDraft is built in exactly one place: the yes branch"

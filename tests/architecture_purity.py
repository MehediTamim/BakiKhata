"""Domain purity: the stdlib allowlist and the calls that read the outside world.
Kept apart from architecture_rules.py so each file stays small."""

import ast

# zoneinfo is deliberately absent: ZoneInfo reads tz files from disk.
DOMAIN_STDLIB: frozenset[str] = frozenset(
    {
        "__future__", "abc", "bisect", "collections", "dataclasses", "datetime", "decimal",
        "enum", "fractions", "functools", "hashlib", "heapq", "itertools", "json", "math",
        "operator", "re", "string", "types", "typing", "unicodedata",
    }
)  # fmt: skip
BANNED_BUILTIN_CALLS: frozenset[str] = frozenset(
    {"open", "__import__", "eval", "exec", "input", "print"}
)
BANNED_ATTRIBUTE_CALLS: frozenset[str] = frozenset({"now", "utcnow", "today", "import_module"})


def _call_name(node: ast.Call) -> str | None:
    func = node.func
    if isinstance(func, ast.Name) and func.id in BANNED_BUILTIN_CALLS:
        return f"{func.id}()"
    if isinstance(func, ast.Attribute) and func.attr in BANNED_ATTRIBUTE_CALLS:
        return f".{func.attr}()"
    return None


def impure_calls(tree: ast.AST) -> list[str]:
    """Details of calls that touch files, the clock, the console or dynamic imports."""
    names = (_call_name(n) for n in ast.walk(tree) if isinstance(n, ast.Call))
    return [f"domain must not call {name}" for name in names if name]

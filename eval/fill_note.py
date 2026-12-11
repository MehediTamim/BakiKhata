"""Fill and check the design note's figures. Every figure in `## Results`
is a marker `<!-- num:KEY -->VALUE<!-- /num -->` whose value comes from eval/note-numbers.json;
a figure typed by hand fails --check. Stdlib only."""

import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
NOTE: Final = ROOT / "design-note.md"
NUMBERS: Final = ROOT / "eval" / "note-numbers.json"
MARKER: Final = re.compile(r"<!-- num:([\w.]+) -->(.*?)<!-- /num -->", re.DOTALL)
_DEV: Final = re.compile(r"<!-- dev-results -->.*?<!-- /dev-results -->", re.DOTALL)
_RESULTS: Final = re.compile(r"^## Results\n(.*?)(?=^## |\Z)", re.DOTALL | re.MULTILINE)
_BARE: Final = re.compile(r"\d+(?:[.,]\d+)?\s?(?:%|ms\b|s\b|MB\b|GB\b)|\d+/\d+")


class MissingNumber(KeyError):  # noqa: N818 - the name is the plan's term
    """A marker names a key that eval/note-numbers.json does not hold."""


def fill(text: str, numbers: Mapping[str, str]) -> str:
    def swap(found: re.Match[str]) -> str:
        key = found.group(1)
        if key not in numbers:
            raise MissingNumber(key)
        return f"<!-- num:{key} -->{numbers[key]}<!-- /num -->"

    return MARKER.sub(swap, text)


def _bare_figures(text: str) -> list[str]:
    results = _RESULTS.search(text)
    if results is None:
        return []
    section = MARKER.sub("", _DEV.sub("", results.group(1)))
    return [f"bare figure in Results: {m.group(0)!r}" for m in _BARE.finditer(section)]


def check(text: str, numbers: Mapping[str, str]) -> list[str]:
    problems = []
    for found in MARKER.finditer(text):
        key, value = found.group(1), found.group(2)
        if key not in numbers:
            problems.append(f"unknown key (no value yet): {key}")
        elif value != numbers[key]:
            problems.append(f"stale value for {key}")
    return problems + _bare_figures(text)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        text = NOTE.read_text(encoding="utf-8")
        numbers: dict[str, str] = json.loads(NUMBERS.read_text(encoding="utf-8"))
    except OSError as error:
        print(f"cannot read {Path(error.filename or '').name}: run `make report` first")
        return 1
    if args == ["--check"]:
        problems = check(text, numbers)
        print("\n".join(problems))
        return 1 if problems else 0
    try:
        NOTE.write_text(fill(text, numbers), encoding="utf-8")
    except MissingNumber as error:
        print(f"no value for {error.args[0]}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

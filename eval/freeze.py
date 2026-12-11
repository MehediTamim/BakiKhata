"""Freeze manifest: sha256 of the prompt (examples are inline in it), the language
lexicons and the thresholds. `check` names every file that changed since `write`."""

import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
MANIFEST: Final = ROOT / "eval" / "freeze.json"
_LANG: Final = "src/bakikhata/domain/language/"
FROZEN: Final[tuple[str, ...]] = (
    "prompts/intent.md",
    _LANG + "direction_words.py",
    _LANG + "amount_words.py",
    _LANG + "number_words_bn.py",
    _LANG + "number_words.py",
    "src/bakikhata/domain/settings.py",
)


def digest(root: Path, paths: Sequence[str] = FROZEN) -> dict[str, str]:
    """path -> sha256 of the file bytes; a missing file raises FileNotFoundError."""
    return {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths}


def write(root: Path, out: Path, paths: Sequence[str] = FROZEN) -> None:
    text = json.dumps(digest(root, paths), sort_keys=True, indent=2)
    out.write_text(text + "\n", encoding="utf-8")


def check(root: Path, manifest: Path, paths: Sequence[str] = FROZEN) -> list[str]:
    """Names of files whose hash differs from the manifest, or that it does not list."""
    frozen = json.loads(manifest.read_text(encoding="utf-8"))
    now = digest(root, paths)
    return sorted(p for p in now if frozen.get(p) != now[p])


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["write"]:
        write(ROOT, MANIFEST)
        return 0
    if args == ["check"]:
        changed = check(ROOT, MANIFEST)
        for path in changed:
            print(f"changed since freeze: {path}")
        return 1 if changed else 0
    print("usage: python -m eval.freeze write | check")
    return 2


if __name__ == "__main__":
    sys.exit(main())

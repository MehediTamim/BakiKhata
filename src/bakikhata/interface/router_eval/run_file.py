"""run.json for a router probe run: what was run and which rules produced it.
Nothing time-dependent, so two replays write the same bytes."""

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Final

_INTENT: Final = Path(__file__).resolve().parents[2] / "application" / "intent"
RULES_FILES: Final[tuple[Path, ...]] = (_INTENT / "rules.py", _INTENT / "rule_patterns.py")


def rules_sha256() -> str:
    digest = hashlib.sha256()
    for path in RULES_FILES:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def write_run(out: Path, run: Mapping[str, object]) -> None:
    text = json.dumps(run, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    (out / "run.json").write_text(text, encoding="utf-8")

"""Gate: held-out, adversarial and follow-up cases must all carry the owner's verified_by.
Prints counts, ids and fields only; unverified train cases are reported but do not fail."""

import sys
from pathlib import Path

from eval.label_sheet import VERIFIER
from eval.load import CaseError, load_cases

CASES_DIR = Path(__file__).parent / "cases"
# only <name>.jsonl is read, so dropped cases in <name>.excluded.jsonl never count
GATED = ("heldout", "adversarial", "followups")


def problem(name: str, cases_dir: Path | None = None) -> str | int:
    """The unverified count, or a line naming why the file cannot be counted.
    The folder is looked up per call so tests can repoint CASES_DIR."""
    path = (cases_dir or CASES_DIR) / f"{name}.jsonl"
    try:
        cases = load_cases(path)
    except CaseError as err:
        return f"invalid: {name}.jsonl {err.case_id} {err.field}"
    except OSError:
        cases = []
    if not cases:
        return f"missing or empty: {name}.jsonl"
    return sum(1 for case in cases if case.verified_by != VERIFIER)


def main() -> int:
    failing = False
    for name in GATED:
        found = problem(name)
        if isinstance(found, str) or found:
            print(found if isinstance(found, str) else f"unverified: {name}.jsonl {found}")
            failing = True
    print(f"train unverified (not gating): {problem('train')}")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())

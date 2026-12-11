"""Label sheet for the owner: export a case file to CSV; label_apply writes checked rows back.
Sheets are UTF-8 with a BOM so spreadsheets show Bangla correctly."""

import csv
import sys
from collections.abc import Iterator
from pathlib import Path

from eval import sheet_context as ctx
from eval.label_apply import REVIEW_DIR, VERIFIER, apply
from eval.load import load_cases, load_shop
from eval.schema import Case, Customer, Expectation, Turn
from eval.sheet_cells import COLUMNS, LABELS

__all__ = ["COLUMNS", "VERIFIER", "apply", "export", "main"]
ARGS = 2
USAGE = "usage: python -m eval.label_sheet export FILE [--force] | apply FILE"


def _cells(e: Expectation | None) -> dict[str, str]:
    if e is None:
        return dict.fromkeys(LABELS, "")
    return {k: "" if (v := getattr(e, k)) is None else str(v) for k in LABELS}


def _row(row_id: str, case: Case, turn: Turn, shop: tuple[Customer, ...]) -> dict[str, str]:
    customer = turn.expect.customer if turn.expect else None
    return {
        "id": row_id, "say": turn.say, "after_s": str(turn.after_s), "context": ctx.context(case),
        **_cells(turn.expect), "customer_name": ctx.customer_name(customer, case, shop),
        "balance": ctx.balance(customer, case, shop), "language": case.language,
        "tags": " ".join(sorted(case.tags)), "natural": "", "ok": "", "note": "",
    }  # fmt: skip


def _case_rows(case: Case, shop: tuple[Customer, ...]) -> Iterator[dict[str, str]]:
    """Rows are `<id>` for a one-turn case and `<id>#n` otherwise (apply matches this)."""
    multi = len(case.turns) > 1
    for number, turn in enumerate(case.turns, start=1):
        row = _row(f"{case.id}#{number}" if multi else case.id, case, turn, shop)
        row["note"] = (case.note or "") if number == 1 else ""
        yield row


def export(path: Path, out_dir: Path = REVIEW_DIR, *, force: bool = False) -> tuple[Path, int]:
    """Write <out_dir>/<stem>.csv; refuse to replace an existing sheet (the owner's work)
    unless force. Return the sheet and its row count."""
    sheet = out_dir / f"{path.stem}.csv"
    if sheet.exists() and not force:
        raise FileExistsError(sheet.name)
    shop = load_shop(path.parent / "shop.json")
    rows = [row for case in load_cases(path) for row in _case_rows(case, shop)]
    out_dir.mkdir(parents=True, exist_ok=True)
    with sheet.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return sheet, len(rows)


def _export(target: Path, force: bool) -> int:
    try:
        sheet, count = export(target, REVIEW_DIR, force=force)
    except FileExistsError:
        print(f"refusing: {target.stem}.csv exists; --force starts over and loses its edits")
        return 1
    print(f"{sheet}: {count} rows")
    return 0


def main(argv: list[str]) -> int:
    args = [a for a in argv if a != "--force"]
    force = len(args) < len(argv)
    if len(args) != ARGS or args[0] not in {"export", "apply"} or (force and args[0] == "apply"):
        print(USAGE)
        return 2
    if args[0] == "export":
        return _export(Path(args[1]), force)
    apply(Path(args[1]), REVIEW_DIR / f"{Path(args[1]).stem}.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

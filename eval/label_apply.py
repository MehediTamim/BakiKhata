"""Apply side of the label sheet: write checked CSV rows back into a case file.
Never changes `say`, writes nothing unless every row validates, prints ids only."""

import csv
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from eval.load import load_shop, parse_line
from eval.rules import CaseError, validate
from eval.sheet_cells import (
    EDITABLE,
    NATURAL_NO,
    OK_DROP,
    OK_YES,
    BadCellError,
    cell_problems,
    label,
    natural_value,
    ok_value,
)

REVIEW_DIR = Path(__file__).parent / "review"
VERIFIER = "mehedi"
Rows = dict[str, dict[str, str]]


def _slots(raw: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    """(row id, say, dict holding 'expect') per turn; `<id>` for one turn, `<id>#n` otherwise."""
    turns = raw.get("turns")
    if turns is None:
        return [(raw["id"], raw["say"], raw)]
    if len(turns) == 1:
        return [(raw["id"], turns[0]["say"], turns[0])]
    return [(f"{raw['id']}#{n}", t["say"], t) for n, t in enumerate(turns, start=1)]


def _status(raw: dict[str, Any], rows: Rows) -> str:
    """'drop' when any row says drop; else 'all' when every turn with an expect is ok
    (and one exists), 'partial' or 'none'."""
    slots = _slots(raw)
    if any(ok_value(rows[i]) == OK_DROP for i, _, _ in slots if i in rows):
        return "drop"
    marked = [i in rows and ok_value(rows[i]) in OK_YES for i, _, h in slots if h.get("expect")]
    if marked and all(marked):
        return "all"
    return "partial" if any(marked) else "none"


def _rewrite(raw: dict[str, Any], rows: Rows) -> None:
    """Tags and language are case-level: the first expect row's cells count.
    natural=n on any row adds `unnatural`; non-empty notes of all rows are kept."""
    slots = _slots(raw)
    firsts = [rows[i] for i, _, h in slots if h.get("expect")]
    for row_id, _, holder in slots:
        if holder.get("expect") is not None:
            holder["expect"] = label(rows[row_id])
    case_rows = [rows[i] for i, _, _ in slots if i in rows]
    tags = set(firsts[0]["tags"].split())
    if any(natural_value(r) in NATURAL_NO for r in case_rows):
        tags.add("unnatural")
    raw["tags"], raw["language"] = sorted(tags), firsts[0]["language"].strip()
    note = "; ".join(r["note"].strip() for r in case_rows if r["note"].strip())
    if note:
        raw["note"] = note
    raw["verified_by"] = VERIFIER


def _read_sheet(sheet: Path) -> tuple[Rows, list[tuple[str, str]]]:
    """Rows by id (blank spreadsheet rows skipped) and the structural problems found.
    Only editable columns are read, so read-only cells may change freely."""
    rows: Rows = {}
    problems: list[tuple[str, str]] = []
    with sheet.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not set(EDITABLE) <= set(reader.fieldnames or ()):
            raise SystemExit(_fail([("sheet", "columns")]))
        for raw_row in reader:
            row = {k: (raw_row.get(k) or "") for k in EDITABLE}
            if not any(v.strip() for v in row.values()):
                continue
            if row["id"] in rows:
                problems.append((row["id"], "duplicate"))
            problems += [(row["id"], field) for field in cell_problems(row)]
            rows[row["id"]] = row
    return rows, problems


def _fail(problems: list[tuple[str, str]]) -> int:
    for case_id, field in problems:
        print(f"invalid: {case_id} {field}")  # ids and fields only, never text
    return 1


def _excluded(path: Path) -> Path:
    return path.with_name(f"{path.stem}.excluded.jsonl")


def _excluded_ids(path: Path) -> set[str]:
    """Ids already moved out by an earlier ok=drop (the excluded file holds our own lines)."""
    found = _excluded(path)
    text = found.read_text(encoding="utf-8") if found.exists() else ""
    return {json.loads(line)["id"] for line in text.splitlines() if line.strip()}


def _say_problems(raws: list[dict[str, Any]], rows: Rows, gone: set[str]) -> list[tuple[str, str]]:
    """A drop row whose case was already excluded (an earlier apply) is not a problem."""
    said = {row_id: say for raw in raws for row_id, say, _ in _slots(raw)}
    problems = [
        (row_id, "id")
        for row_id, row in rows.items()
        if row_id not in said and not (ok_value(row) == OK_DROP and row_id.split("#")[0] in gone)
    ]
    problems += [
        (row_id, "say")
        for row_id, row in rows.items()
        if row_id in said and row["say"] != said[row_id]
    ]
    return problems


def _atomic_write(path: Path, data: bytes, like: Path) -> None:
    """Temp file in the same folder, fsync, then os.replace; the mode is copied from `like`."""
    tmp_name = ""
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as tmp:
            tmp_name = tmp.name
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        shutil.copymode(like, tmp_name)
        os.replace(tmp_name, path)
    finally:
        if tmp_name:
            Path(tmp_name).unlink(missing_ok=True)


def _convert(raw: dict[str, Any], rows: Rows, ids: frozenset[str]) -> bytes:
    _rewrite(raw, rows)
    text = json.dumps(raw, ensure_ascii=False)
    validate(parse_line(text), ids)
    return text.encode("utf-8")


def _convert_all(
    cases: dict[int, dict[str, Any]], status: dict[int, str], rows: Rows, ids: frozenset[str]
) -> tuple[dict[int, bytes], list[tuple[str, str]]]:
    """New bytes per line number for every fully ok case, and the cases that failed."""
    new: dict[int, bytes] = {}
    problems: list[tuple[str, str]] = []
    for number in (n for n, state in status.items() if state == "all"):
        try:
            new[number] = _convert(cases[number], rows, ids)
        except BadCellError as bad:
            problems.append((cases[number]["id"], str(bad.args[0])))
        except CaseError as err:
            problems.append((err.case_id, err.field))
    return new, problems


def _save(path: Path, lines: list[bytes], new: dict[int, bytes], dropped: list[int]) -> None:
    """Dropped lines are appended to <stem>.excluded.jsonl first, so a crash between the two
    replaces can only leave a case in both files; a re-run never appends an id twice."""
    gone = _excluded_ids(path)
    fresh = [
        lines[n] for n in dropped if json.loads(lines[n].decode("utf-8-sig"))["id"] not in gone
    ]
    if fresh:
        excluded = _excluded(path)
        old = excluded.read_bytes() if excluded.exists() else b""
        old += b"\n" if old and not old.endswith(b"\n") else b""
        _atomic_write(excluded, old + b"".join(line + b"\n" for line in fresh), path)
    if new or dropped:
        kept = [new.get(n, line) for n, line in enumerate(lines) if n not in dropped]
        _atomic_write(path, b"\n".join(kept), path)


def apply(path: Path, sheet: Path | None = None) -> int:
    """Write checked rows back and print a summary; return how many cases were verified."""
    rows, problems = _read_sheet(sheet or REVIEW_DIR / f"{path.stem}.csv")
    ids = frozenset(c.id for c in load_shop(path.parent / "shop.json"))
    lines = path.read_bytes().split(b"\n")
    cases = {n: json.loads(x.decode("utf-8-sig")) for n, x in enumerate(lines) if x.strip()}
    problems += _say_problems(list(cases.values()), rows, _excluded_ids(path))
    status = {n: _status(r, rows) for n, r in cases.items()}
    new, bad = ({}, []) if problems else _convert_all(cases, status, rows, ids)
    if problems or bad:
        raise SystemExit(_fail(problems + bad))
    dropped = [n for n, state in status.items() if state == "drop"]
    _save(path, lines, new, dropped)
    states = list(status.values())
    print(f"applied {len(new)}\nskipped (not ok) {states.count('none')}")
    for label_name, ids_of in (("partial", "partial"), ("dropped", "drop")):
        found = [cases[n]["id"] for n, state in status.items() if state == ids_of]
        if found:
            print(f"{label_name}: " + " ".join(found))
    return len(new)

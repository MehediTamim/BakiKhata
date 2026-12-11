"""Leakage audit: no held-out or adversarial case may be a near-copy of a train case.
Output carries ids and scores only, never case text."""

import math
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from eval.load import load_cases, load_shop
from eval.make_variants import SWAPS, TO_ASCII
from eval.schema import Case, Customer

CASES = Path(__file__).resolve().parent / "cases"
REPORT = CASES.parent / "leakage.md"
THRESHOLD = 0.95
REVIEW = 0.85
_WORD = re.compile(r"[a-z]+")
_CANON = {b: a for a, b in SWAPS}
MASK = "<c>"
Row = tuple[str, str, float]


class Summary(NamedTuple):
    flagged: int
    total: int
    band: int
    masked: int
    heldout_pairs: int


def canonical(text: str) -> str:
    """NFC, lowercase, ASCII digits, one spelling per swap pair; names are left alone."""
    plain = unicodedata.normalize("NFC", text).lower().translate(TO_ASCII)
    return _WORD.sub(lambda m: _CANON.get(m.group(), m.group()), plain)


def char_ngrams(text: str, n: int = 3) -> Counter[str]:
    padded = f" {' '.join(text.lower().split())} "
    return Counter(padded[i : i + n] for i in range(max(len(padded) - n + 1, 1)))


def cosine(a: Counter[str], b: Counter[str]) -> float:
    dot = sum(count * b[gram] for gram, count in a.items())
    norm = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return dot / norm if norm else 0.0


def name_pattern(shop: tuple[Customer, ...]) -> re.Pattern[str] | None:
    """Every shop name and nickname, longest first; a name may carry a suffix (karimer)."""
    names = {canonical(n) for c in shop for n in (c.name_bn, c.name_latin, c.nickname_bn,
             c.nickname_latin) if n}  # fmt: skip
    if not names:
        return None
    alternatives = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alternatives})")


def masked(text: str, pattern: re.Pattern[str] | None) -> str:
    """Canonical text with every shop name replaced by <c>, so a name swap scores as a copy."""
    plain = canonical(text)
    return pattern.sub(MASK, plain) if pattern else plain


def _vector(case: Case, pattern: re.Pattern[str] | None = None) -> Counter[str]:
    return char_ngrams(masked(" ".join(t.say for t in case.turns), pattern))


def audit(
    train: list[Case], probes: list[Case], pattern: re.Pattern[str] | None = None
) -> list[Row]:
    """One (probe id, nearest train id, score) row per probe; ties keep the earlier train id."""
    vectors = [(t.id, _vector(t, pattern)) for t in train]
    rows: list[Row] = []
    for probe in probes:
        vec, best = _vector(probe, pattern), ("-", 0.0)
        for train_id, other in vectors:
            score = cosine(vec, other)
            best = (train_id, score) if score > best[1] else best
        rows.append((probe.id, *best))
    return rows


def near_pairs(cases: list[Case], pattern: re.Pattern[str] | None) -> list[Row]:
    """Pairs inside one set scoring at the flag threshold or above."""
    vectors = [(c.id, _vector(c, pattern)) for c in cases]
    return [
        (a, b, score)
        for i, (a, va) in enumerate(vectors)
        for b, vb in vectors[i + 1 :]
        if (score := cosine(va, vb)) >= THRESHOLD
    ]


def _table(rows: Sequence[Row], other: str = "nearest train") -> list[str]:
    head = [f"| case | {other} | score |", "|---|---|---|"]
    return head + [f"| {p} | {t} | {s:.3f} |" for p, t, s in rows]


def render(rows: list[Row], masked_rows: Sequence[Row] = (), pairs: Sequence[Row] = ()) -> str:
    flagged = [r for r in rows if r[2] >= THRESHOLD]
    band = [r for r in rows if REVIEW <= r[2] < THRESHOLD]
    lines = [
        "# Leakage audit",
        "",
        "Canonical text (NFC, lowercase, ASCII digits, one spelling per pair), character 3-gram",
        f"cosine against train. Flagged at {THRESHOLD} or above; review band {REVIEW} to below it.",
        f"Flagged: {len(flagged)} of {len(rows)}. Review band: {len(band)}.",
        "Second score: the same with every shop name and nickname replaced by <c> (report only;",
        f"no rewrite). Flagged with names masked: {len(masked_rows)}. Held-out near-duplicate",
        f"pairs (held-out against held-out, names masked, {THRESHOLD} or above): {len(pairs)}.",
        "",
        "## Flagged",
        "",
        *_table(flagged),
        "",
        "## Review band",
        "",
        *_table(band),
        "",
        "## Flagged with names masked",
        "",
        *_table(masked_rows),
        "",
        "## Held-out near-duplicates",
        "",
        *_table(pairs, "other held-out"),
        "",
        "## All cases",
        "",
        *_table(rows),
    ]
    return "\n".join(lines) + "\n"


def run(cases_dir: Path, report: Path) -> Summary:
    train = load_cases(cases_dir / "train.jsonl")
    variants = cases_dir / "train_variants.jsonl"
    if variants.exists():
        train += load_cases(variants)
    heldout = load_cases(cases_dir / "heldout.jsonl")
    probes = heldout + load_cases(cases_dir / "adversarial.jsonl")
    pattern = name_pattern(load_shop(cases_dir / "shop.json"))
    rows = audit(train, probes)
    masked_rows = [r for r in audit(train, probes, pattern) if r[2] >= THRESHOLD]
    pairs = near_pairs(heldout, pattern)
    report.write_text(render(rows, masked_rows, pairs), encoding="utf-8")
    flagged = sum(r[2] >= THRESHOLD for r in rows)
    band = sum(REVIEW <= r[2] < THRESHOLD for r in rows)
    return Summary(flagged, len(rows), band, len(masked_rows), len(pairs))


def main() -> int:
    found = run(CASES, REPORT)
    print(f"flagged: {found.flagged} of {found.total} (review band: {found.band})")
    print(f"names masked: flagged {found.masked} of {found.total}")
    print(f"heldout near-duplicate pairs: {found.heldout_pairs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

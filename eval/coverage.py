"""Coverage matrix of the eval case files: counts only, so it is safe for held-out.
Writes eval/coverage.md (intent by language, then tag counts, per file)."""

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from eval.load import load_cases
from eval.schema import LANGUAGES, TAGS, Case

CASES_DIR = Path(__file__).parent / "cases"
OUT = Path(__file__).parent / "coverage.md"
FILES = ("train", "train_variants", "heldout", "adversarial", "followups")
LANG_ORDER = ("bangla", "banglish", "english", "mixed")


def first_intent(case: Case) -> str:
    """The intent of the first turn that carries an expectation; 'null' when it has none."""
    for turn in case.turns:
        if turn.expect is not None:
            return turn.expect.intent or "null"
    return "null"


def intent_language_counts(cases: Sequence[Case]) -> dict[str, Counter[str]]:
    table: dict[str, Counter[str]] = {}
    for case in cases:
        table.setdefault(first_intent(case), Counter())[case.language] += 1
    return table


def tag_counts(cases: Sequence[Case]) -> Counter[str]:
    return Counter(tag for case in cases for tag in case.tags)


def _intent_table(cases: Sequence[Case]) -> list[str]:
    rows = ["| intent | " + " | ".join(LANG_ORDER) + " | total |", "|---|" + "---|" * 5]
    for intent, by_lang in sorted(intent_language_counts(cases).items()):
        cells = " | ".join(str(by_lang[lang]) for lang in LANG_ORDER)
        rows.append(f"| {intent} | {cells} | {sum(by_lang.values())} |")
    return rows


def _tag_table(files: Mapping[str, Sequence[Case]]) -> list[str]:
    counts = {name: tag_counts(cases) for name, cases in files.items()}
    rows = ["| tag | " + " | ".join(files) + " |", "|---|" + "---|" * len(files)]
    for tag in sorted(TAGS):
        cells = [counts[name][tag] for name in files]
        if any(cells):
            rows.append(f"| {tag} | " + " | ".join(map(str, cells)) + " |")
    return rows


def render(files: Mapping[str, Sequence[Case]]) -> str:
    if frozenset(LANG_ORDER) != LANGUAGES:
        raise ValueError("LANG_ORDER must list every language once, so each gets a column")
    out = ["# Eval coverage", "", "Counts only. Intent is the first turn's expected intent.", ""]
    out += ["| file | cases |", "|---|---|"]
    out += [f"| {name} | {len(cases)} |" for name, cases in files.items()]
    for name, cases in files.items():
        out += ["", f"## {name}: intent by language", "", *_intent_table(cases)]
    return "\n".join([*out, "", "## Tags", "", *_tag_table(files)]) + "\n"


def main() -> None:
    files = {
        name: load_cases(CASES_DIR / f"{name}.jsonl")
        for name in FILES
        if (CASES_DIR / f"{name}.jsonl").exists()
    }
    OUT.write_text(render(files), encoding="utf-8")
    print(f"wrote {OUT.name}: " + ", ".join(f"{n} {len(c)}" for n, c in files.items()))


if __name__ == "__main__":
    main()

"""Augment the train split only: digit script swaps, Banglish spelling swaps, one typo.
Labels, seed and group are copied unchanged; the output is rewritten whole, seed 13."""

import dataclasses
import random
import re
import sys
from collections.abc import Callable
from pathlib import Path

from eval.load import load_cases, load_shop, to_line
from eval.schema import Case, Customer, Turn

CASES = Path(__file__).resolve().parent / "cases"
SEED = 13
MIN_TYPO_LEN = 4
TO_BANGLA = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# spelling only: no direction, payment, credit or negation words, so labels cannot move
SWAPS = (
    ("taka", "tk"), ("ekhon", "akhon"), ("koro", "koren"), ("ache", "ase"),
    ("bhai", "vai"), ("ekta", "akta"), ("shob", "sob"), ("onek", "anek"),
    ("hisab", "hishab"), ("ekdom", "ekdum"), ("ajke", "aj"), ("dokan", "dukan"),
)  # fmt: skip
_SWAP_MAP = {a: b for a, b in SWAPS} | {b: a for a, b in SWAPS}
# a typo in an amount or direction word could change the label, so those words keep their spelling
# fmt: off
NUMBER_WORDS = frozenset({
    "hajar", "hazar", "hajaar", "hazaar", "thousand", "hundred", "lakh", "koti", "crore",
    "shoto", "pach", "panch", "dosh", "bish", "trish", "chollish", "ponchash", "shat", "sottor",
    "ashi", "nobboi", "arai", "dedh", "sare", "poune", "shoa", "zero", "one", "two", "three",
    "four", "five", "seven", "eight", "nine", "eleven", "twelve", "twenty", "thirty", "forty",
    "fifty", "sixty", "seventy", "eighty", "ninety",
})
DIRECTION_WORDS = frozenset({
    "baki", "bakki", "bakir", "bakite", "dhar", "dhare", "credit", "dues", "dilam", "dilo",
    "dilen", "dilum", "dise", "disi", "disilo", "diye", "diyechi", "diyese", "nilam", "nilo",
    "nilen", "nilum", "nise", "nisse", "niye", "niyechi", "niyese", "joma", "jama", "shodh",
    "sodh", "shod", "porishodh", "payment", "paid", "repaid", "received", "settled", "owes",
    "took", "lent", "borrowed", "gave", "give", "pabe", "dibe", "debe", "pelam", "pailam",
    "paisi", "ferot", "ferat",
})
# fmt: on
_KEEP_SPELLING = NUMBER_WORDS | DIRECTION_WORDS
_WORD = re.compile(r"[A-Za-z]+")
_BANGLA_DIGIT = re.compile("[০-৯]")
_TOKEN = re.compile(r"\S+")


def _digits(text: str) -> str:
    return text.translate(TO_BANGLA if text.translate(TO_BANGLA) != text else TO_ASCII)


def _spelling(text: str) -> str:
    def swap(found: re.Match[str]) -> str:
        word = found.group()
        new = _SWAP_MAP.get(word.lower())
        if new is None:
            return word
        return new.capitalize() if word[0].isupper() else new

    return _WORD.sub(swap, text)


def _typo_candidate(word: str, names: frozenset[str]) -> bool:
    plain = _WORD.fullmatch(word) is not None and len(word) >= MIN_TYPO_LEN
    lower = word.lower()
    return plain and lower not in names | _KEEP_SPELLING and len(set(word)) > 1


def _typo(text: str, rng: random.Random, names: frozenset[str]) -> str:
    """Swap two adjacent different letters in one plain Latin word that is not a name."""
    spans = [m for m in _TOKEN.finditer(text) if _typo_candidate(m.group(), names)]
    if not spans:
        return text
    found = rng.choice(spans)
    word = found.group()
    at = rng.choice([i for i in range(len(word) - 1) if word[i] != word[i + 1]])
    typo = word[:at] + word[at + 1] + word[at] + word[at + 2 :]
    return text[: found.start()] + typo + text[found.end() :]


def name_tokens(shop: tuple[Customer, ...]) -> frozenset[str]:
    """Lowercase Latin tokens of every name and nickname, so typos never touch them."""
    parts = [x for c in shop for x in (c.name_latin, c.nickname_latin) if x]
    return frozenset(t.lower() for p in parts for t in _WORD.findall(p))


def _retext(case: Case, fn: Callable[[str], str], *, first_only: bool) -> Case:
    turns: list[Turn] = []
    done = False
    for turn in case.turns:
        new = turn.say if done else fn(turn.say)
        done = done or (first_only and new != turn.say)
        turns.append(dataclasses.replace(turn, say=new))
    return dataclasses.replace(case, turns=tuple(turns))


def _retag(tags: frozenset[str], case: Case) -> frozenset[str]:
    """bangla_digits must describe the transformed text, not the source."""
    has = any(_BANGLA_DIGIT.search(t.say) for t in case.turns)
    return tags | {"bangla_digits"} if has else tags - {"bangla_digits"}


def variants(case: Case, rng: random.Random, names: frozenset[str] = frozenset()) -> list[Case]:
    """Up to three variants (digits, spelling, typo); an unchanged text gives none."""
    steps: list[tuple[Callable[[str], str], bool, bool]] = [
        (_digits, False, False),
        (_spelling, False, False),
        (lambda t: _typo(t, rng, names), True, True),
    ]
    out: list[Case] = []
    for fn, first_only, is_typo in steps:
        changed = _retext(case, fn, first_only=first_only)
        if changed.turns == case.turns:
            continue
        tags = _retag(case.tags | {"typo"} if is_typo else case.tags, changed)
        out.append(
            dataclasses.replace(
                changed,
                id="tv-0000",
                source="variant",
                tags=tags,
                verified_by=None,
                variant_of=case.id,
            )
        )
    return out


def build(train: Path, out: Path) -> int:
    """Write every variant of the train file to out, replacing it; returns the count."""
    if train.name != "train.jsonl":
        raise ValueError("variants are built from train.jsonl only")
    rng = random.Random(SEED)  # noqa: S311 - reproducible augmentation, not security
    names = name_tokens(load_shop(train.parent / "shop.json"))
    made = [v for case in load_cases(train) for v in variants(case, rng, names)]
    numbered = [dataclasses.replace(v, id=f"tv-{n:04d}") for n, v in enumerate(made, start=1)]
    out.write_text("".join(to_line(c) + "\n" for c in numbered), encoding="utf-8")
    return len(numbered)


def main(argv: list[str]) -> int:
    train = Path(argv[0]) if argv else CASES / "train.jsonl"
    print(f"wrote {build(train, train.parent / 'train_variants.jsonl')} variants")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

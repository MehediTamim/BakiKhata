"""Tests for the shared intent prompt: its file format, its rendering and its examples.
The examples must cover every intent, name no shop customer and copy no eval sentence."""

import hashlib
import json
import unicodedata
from pathlib import Path

import pytest
from eval.leakage import canonical, char_ngrams, cosine
from eval.load import load_cases

from bakikhata.application.ports import Attempt
from bakikhata.domain.conversation.intent import Intent
from bakikhata.infrastructure.ollama.intent_reply import parse_reply
from bakikhata.infrastructure.ollama.prompt import (
    DEFAULT_PROMPT,
    Example,
    IntentPrompt,
    load_prompt,
    messages,
)

CASES = Path(__file__).resolve().parents[3] / "eval" / "cases"
GOOD_SECTIONS = {
    "system": "Answer with JSON.",
    "examples": '- hi => {"intent": "other", "customer_text": "", "amount_text": ""}',
    "user": "Examples:\n{examples}\n\n{retry}Message: {message}",
    "retry": "Try again.",
}


@pytest.fixture(scope="module")
def prompt() -> IntentPrompt:
    return load_prompt(DEFAULT_PROMPT)


def _user(prompt: IntentPrompt, text: str, attempt: Attempt = Attempt.FIRST) -> str:
    return messages(prompt, text, attempt)[1]["content"]


def _write(tmp_path: Path, sections: list[tuple[str, str]]) -> Path:
    body = "".join(f"## {name}\n{text}\n\n" for name, text in sections)
    path = tmp_path / "intent.md"
    path.write_text("A note for humans.\n\n" + body, encoding="utf-8")
    return path


def test_default_prompt_loads(prompt: IntentPrompt) -> None:
    assert all([prompt.system, prompt.user, prompt.retry])
    assert len(prompt.examples) == 12
    assert prompt.sha256 == hashlib.sha256(DEFAULT_PROMPT.read_bytes()).hexdigest()


_GOOD = list(GOOD_SECTIONS.items())
_BAD_EXAMPLE = ("examples", "- a message with no arrow")
_BAD_ANSWER = ("examples", "- hi => not json")
_NO_MESSAGE = ("user", "{examples}\n{retry}Message:")
_TWO_EXAMPLES = ("user", "{examples}\n{examples}\n{retry}Message: {message}")


@pytest.mark.parametrize(
    ("sections", "named"),
    [
        (_GOOD[:3], "retry"),
        ([*_GOOD, ("system", "again")], "system"),
        ([*_GOOD, ("notes", "x")], "notes"),
        ([_GOOD[0], _BAD_EXAMPLE, *_GOOD[2:]], "examples"),
        ([_GOOD[0], _BAD_ANSWER, *_GOOD[2:]], "'examples' line 1"),
        ([*_GOOD[:2], _NO_MESSAGE, _GOOD[3]], "{message}"),
        ([*_GOOD[:2], _TWO_EXAMPLES, _GOOD[3]], "{examples}"),
    ],
    ids=[
        "missing",
        "repeated",
        "unknown",
        "example-shape",
        "example-answer",
        "placeholder-missing",
        "placeholder-twice",
    ],
)
def test_bad_files_name_the_problem(
    tmp_path: Path, sections: list[tuple[str, str]], named: str
) -> None:
    with pytest.raises(ValueError, match=named.replace("{", r"\{").replace("}", r"\}")):
        load_prompt(_write(tmp_path, sections))


def test_a_good_file_strips_each_section(tmp_path: Path) -> None:
    loaded = load_prompt(_write(tmp_path, _GOOD))
    assert (loaded.system, loaded.user, loaded.retry) == (
        GOOD_SECTIONS["system"],
        GOOD_SECTIONS["user"],
        GOOD_SECTIONS["retry"],
    )
    answer = '{"intent": "other", "customer_text": "", "amount_text": ""}'
    assert loaded.examples == (Example("hi", answer),)


def test_blank_lines_between_examples_are_skipped(tmp_path: Path) -> None:
    answer = GOOD_SECTIONS["examples"].partition(" => ")[2]
    examples = ("examples", f"- a => {answer}\n\n  - b => {answer}")
    loaded = load_prompt(_write(tmp_path, [_GOOD[0], examples, *_GOOD[2:]]))
    assert loaded.examples == (Example("a", answer), Example("b", answer))


def test_first_attempt_renders_examples_then_message(prompt: IntentPrompt) -> None:
    system, user = messages(prompt, "করিম ৫০০", Attempt.FIRST)
    assert system == {"role": "system", "content": prompt.system}
    assert user["role"] == "user"
    assert user["content"].endswith("Message: করিম ৫০০")
    assert all(f"- {e.message} => {e.answer}" in user["content"] for e in prompt.examples)
    assert prompt.retry not in user["content"]


def test_retry_changes_only_the_tail(prompt: IntentPrompt) -> None:
    first = messages(prompt, "করিম ৫০০", Attempt.FIRST)
    retry = messages(prompt, "করিম ৫০০", Attempt.RETRY)
    assert first[0] == retry[0]
    head = first[1]["content"][: first[1]["content"].index("Message: ")]
    assert retry[1]["content"].startswith(head)
    assert f"{prompt.retry}\n\nMessage: করিম ৫০০" in retry[1]["content"]


def test_static_prefix_is_shared(prompt: IntentPrompt) -> None:
    a, b = _user(prompt, "a"), _user(prompt, "b")
    assert a[: a.index("Message: ")] == b[: b.index("Message: ")]


def test_message_text_is_never_substituted(prompt: IntentPrompt) -> None:
    assert _user(prompt, "{examples} {retry}").endswith("Message: {examples} {retry}")


def test_example_text_is_never_substituted(prompt: IntentPrompt) -> None:
    user = messages(prompt, "hi", Attempt.FIRST, [Example("{message}", "{}")])[1]["content"]
    assert "- {message} => {}" in user


def test_examples_slot_can_be_replaced(prompt: IntentPrompt) -> None:
    user = messages(prompt, "hi", Attempt.FIRST, [Example("x", "{}")])[1]["content"]
    assert [line for line in user.splitlines() if line.startswith("- ")] == ["- x => {}"]


def test_every_intent_has_an_example(prompt: IntentPrompt) -> None:
    assert {parse_reply(e.answer).intent for e in prompt.examples} == set(Intent)


# Case endings the labels strip from a name (tr-0098, tr-0099, tr-0112). A bare -র after a vowel
# is left out: names such as আক্তার end in it.
_ENDINGS = ("কে", "ের", "'র", "\u2019র", "'r", "'s", "\u2019s")
_ENDING_WORDS = frozenset({"ke", "er"})


def test_example_names_carry_no_case_ending(prompt: IntentPrompt) -> None:
    names = [parse_reply(e.answer).customer_text for e in prompt.examples]
    for name in filter(None, names):
        last = name.split()[-1].lower()
        assert last not in _ENDING_WORDS, name
        assert not last.endswith(_ENDINGS), name


_EDGES = ".,?!:;\"'()[]{}=>-"


def _tokens(text: str) -> set[str]:
    # Whitespace split, not \w: Bangla vowel signs are not \w and would cut names apart.
    pieces = (p.strip(_EDGES) for p in unicodedata.normalize("NFC", text).lower().split())
    return {p for p in pieces if p}


def test_prompt_names_no_shop_customer() -> None:
    shop = json.loads((CASES / "shop.json").read_text(encoding="utf-8"))
    fields = ("name_bn", "name_latin", "nickname_bn", "nickname_latin")
    names = {c[f] for c in shop for f in fields if c[f]}
    shared = _tokens(DEFAULT_PROMPT.read_text(encoding="utf-8")) & _tokens(" ".join(names))
    assert shared == set()


# Held-out included: the script reads it, a failure prints ids only.
@pytest.mark.parametrize("split", ["heldout", "adversarial", "followups"])
def test_examples_are_not_eval_sentences(prompt: IntentPrompt, split: str) -> None:
    vectors = [char_ngrams(canonical(e.message)) for e in prompt.examples]
    close: set[str] = set()
    for case in load_cases(CASES / f"{split}.jsonl"):
        says = (char_ngrams(canonical(t.say)) for t in case.turns)
        if any(cosine(s, v) >= 0.95 for s in says for v in vectors):
            close.add(case.id)
    # Ids only, so a failure never prints an eval sentence.
    assert sorted(close) == []

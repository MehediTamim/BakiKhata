"""The shared intent prompt: load prompts/intent.md and render it into chat messages.
The file is hashed so a run records exactly which prompt produced its replies."""

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from bakikhata.application.errors import ModelReplyInvalid
from bakikhata.application.ports import Attempt
from bakikhata.infrastructure.ollama.intent_reply import parse_reply

DEFAULT_PROMPT: Final[Path] = Path(__file__).resolve().parents[4] / "prompts" / "intent.md"

_SECTIONS: Final = ("system", "examples", "user", "retry")
_HEADING: Final = re.compile(r"^## (.*)$", re.MULTILINE)
_SLOT: Final = re.compile(r"\{(examples|retry|message)\}")
_ARROW: Final = " => "


@dataclass(frozen=True, slots=True)
class Example:
    message: str
    answer: str  # the JSON answer, as written in the file


@dataclass(frozen=True, slots=True)
class IntentPrompt:
    system: str
    user: str  # holds {examples}, {retry} and {message} once each
    retry: str
    examples: tuple[Example, ...]
    sha256: str  # of the file's bytes


def load_prompt(path: Path) -> IntentPrompt:
    """Read and check the prompt file; ValueError names the bad section or placeholder."""
    raw = path.read_bytes()
    sections = _sections(raw.decode("utf-8"))
    user = sections["user"]
    for slot in ("{examples}", "{retry}", "{message}"):
        if user.count(slot) != 1:
            raise ValueError(f"section 'user' must hold {slot} exactly once")
    return IntentPrompt(
        system=sections["system"],
        user=user,
        retry=sections["retry"],
        examples=_examples(sections["examples"]),
        sha256=hashlib.sha256(raw).hexdigest(),
    )


def messages(
    prompt: IntentPrompt, text: str, attempt: Attempt, examples: Sequence[Example] | None = None
) -> list[dict[str, str]]:
    """System then user message; only the tail after the examples changes between calls."""
    shown = prompt.examples if examples is None else examples
    fills = {
        "examples": "\n".join(f"- {e.message}{_ARROW}{e.answer}" for e in shown),
        "retry": prompt.retry + "\n\n" if attempt is Attempt.RETRY else "",
        "message": text,
    }
    # One pass: text put into a slot is never scanned again, so a typed "{retry}" stays literal.
    user = _SLOT.sub(lambda m: fills[m.group(1)], prompt.user)
    return [{"role": "system", "content": prompt.system}, {"role": "user", "content": user}]


def _sections(text: str) -> dict[str, str]:
    # Text before the first heading is a note for humans.
    parts = _HEADING.split(text)
    sections: dict[str, str] = {}
    for name, body in zip(parts[1::2], parts[2::2], strict=True):
        key = name.strip()
        if key not in _SECTIONS:
            raise ValueError(f"unknown section {key!r}")
        if key in sections:
            raise ValueError(f"section {key!r} appears twice")
        sections[key] = body.strip()
    missing = [key for key in _SECTIONS if key not in sections]
    if missing:
        raise ValueError(f"missing section {', '.join(repr(k) for k in missing)}")
    return sections


def _examples(body: str) -> tuple[Example, ...]:
    examples: list[Example] = []
    for number, raw in enumerate(body.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        message, arrow, answer = line.removeprefix("- ").partition(_ARROW)
        if not line.startswith("- ") or not arrow or not message.strip() or not answer.strip():
            raise ValueError(f"section 'examples' line {number}: want '- <message> => <json>'")
        _check_answer(answer.strip(), number)
        examples.append(Example(message.strip(), answer.strip()))
    return tuple(examples)


def _check_answer(answer: str, number: int) -> None:
    # A worked example the model copies must itself be a reply the parser accepts.
    try:
        parse_reply(answer)
    except ModelReplyInvalid as err:
        raise ValueError(f"section 'examples' line {number}: answer breaks the schema") from err

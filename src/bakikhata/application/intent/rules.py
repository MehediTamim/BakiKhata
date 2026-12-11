"""The rules tier: answers only when one full-sentence pattern matches and the lexicon agrees.
Otherwise it abstains and the LLM decides; it never sets a direction or reads an amount."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from bakikhata.application.intent.rule_patterns import PATTERNS, Pattern
from bakikhata.domain.conversation.intent import IntentProposal
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.language.direction import read_direction


@dataclass(frozen=True, slots=True)
class RulesAnswer:
    proposal: IntentProposal
    pattern: str


@dataclass(frozen=True, slots=True)
class Abstained:
    reason: Literal["no_match", "several", "direction"]
    patterns: tuple[str, ...]  # ids that matched; () for "no_match"


def read_by_rules(text: str, patterns: Sequence[Pattern] = PATTERNS) -> RulesAnswer | Abstained:
    matches = [(p, m) for p in patterns if (m := p.shape.fullmatch(text))]
    if not matches:
        return Abstained("no_match", ())
    if len(matches) > 1:
        return Abstained("several", tuple(p.id for p, _ in matches))
    pattern, match = matches[0]
    if pattern.direction is not None and read_direction(text).direction != pattern.direction:
        return Abstained("direction", (pattern.id,))
    slots = match.groupdict()
    proposal = IntentProposal(
        pattern.intent, (slots.get("name") or "").strip(), (slots.get("amount") or "").strip(),
        Tier.RULES,
    )  # fmt: skip
    return RulesAnswer(proposal, pattern.id)

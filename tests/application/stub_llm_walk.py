"""Random walks of take_message for the stub-LLM property: a Plan is drawn first, then run.
The model is a stub that answers from the plan, so the same plan replays with other amount_text."""

import json
from dataclasses import dataclass, replace
from pathlib import Path

from hypothesis import strategies as st

from bakikhata.application.errors import ModelUnavailable
from bakikhata.application.ports import Attempt
from bakikhata.application.session import Message, Session
from bakikhata.application.take_message import take_message
from bakikhata.domain.conversation.dialogue_states import AwaitingYesNo
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.khata.entry import Tier
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.language.normalize import normalize
from tests.application.shop_fixtures import (
    BORO_RAHIM,
    CREDIT,
    FATEMA,
    KARIM,
    NOON,
    ROSTER,
    make_shop,
    seeded,
)  # fmt: skip
from tests.fakes.clock import FixedClock
from tests.fakes.in_memory_khata import InMemoryKhata

TRAIN = Path(__file__).parents[2] / "eval" / "cases" / "train.jsonl"
NAMES = ("করিম", "রহিম", "বড় রহিম", "ছোট রহিম", "ফাতেমা", "বাবুল", "জোবেদা", "Nasir")
SAYS = tuple(json.loads(line)["say"] for line in TRAIN.read_text("utf-8").splitlines())
YES = ("হ্যাঁ", "হ্যা", "জি", "yes", "ok", "ঠিক আছে", "হ্যাঁ।")
CHOICES = ("নতুন", "পুরোনো", "regular", "Hasan Mia")
NO = ("না", "no", "না, ৬০০", "না, ৫০০০০", "na")
SEEDED = (
    (KARIM, CREDIT, 700, NOON),
    (BORO_RAHIM, CREDIT, 1500, NOON),
    (FATEMA, CREDIT, 1100, NOON),
)
LIKELY = (Intent.ADD_CREDIT, Intent.ADD_PAYMENT)


@dataclass(frozen=True, slots=True)
class Spec:
    """One model reply: the customer text is a shop name, a word of the sentence, or noise."""

    intent: Intent
    name: str
    word: int
    noise: str
    pick: int
    amount_text: str


@dataclass(frozen=True, slots=True)
class Turn:
    text: str
    advance_s: int
    specs: tuple[Spec, ...]


@dataclass(frozen=True, slots=True)
class Step:
    text: str
    normalized: str
    awaited_yes_no: bool
    before: Khata
    after: Khata
    reply: str


_AMOUNT_TEXT = st.one_of(st.text(max_size=12), st.sampled_from(("", "99999", "৯৯৯৯৯", "০", "500")))
_SPEC = st.builds(
    Spec,
    st.sampled_from((*Intent, *LIKELY, *LIKELY, *LIKELY, *LIKELY)),
    st.sampled_from(NAMES),
    st.integers(0, 6),
    st.text(max_size=10),
    st.sampled_from((0, 0, 0, 1, 2)),
    _AMOUNT_TEXT,
)
_ENTRY_SAYS = st.builds(
    "{} {} টাকা {}".format,
    st.sampled_from(("করিম", "ফাতেমা", "বড় রহিম", "karim", "Nasir")),
    st.sampled_from(("৫০০", "300", "পাঁচশো", "৬০০", "২০০০০০")),
    st.sampled_from(("বাকি নিল", "জমা দিল", "শোধ করল", "baki dilo", "পুরো বাকি শোধ")),
)
_TEXT = st.one_of(
    _ENTRY_SAYS,
    _ENTRY_SAYS,
    st.sampled_from(SAYS),
    st.sampled_from(YES),
    st.sampled_from(YES),
    st.sampled_from(NO),
    st.text(max_size=30),
)
_SPECS = st.tuples(_SPEC, _SPEC, _SPEC)
_TURN = st.builds(Turn, _TEXT, st.integers(0, 200), _SPECS)
_ENTRY_TURN = st.builds(Turn, _ENTRY_SAYS, st.integers(0, 60), _SPECS)
_ANSWER = st.builds(Turn, st.sampled_from((*YES, *YES, *NO, *CHOICES)), st.integers(0, 130), _SPECS)
# An entry sentence is often followed by an answer, so the walks reach writes and not only asks.
_BEAT = st.one_of(
    _TURN.map(lambda t: [t]),
    st.tuples(_ENTRY_TURN, _ANSWER).map(list),
    st.tuples(_ENTRY_TURN, _ANSWER, _ANSWER).map(list),
    st.tuples(_ENTRY_TURN, _ANSWER, _ANSWER, _ANSWER, _ANSWER).map(list),
)
PLANS = st.lists(_BEAT, min_size=1, max_size=3).map(lambda beats: [t for b in beats for t in b][:6])


def _say(text: str) -> Turn:
    spec = Spec(Intent.ADD_CREDIT, "Nasir", 0, "", 0, "")
    return Turn(text, 10, (spec, spec, spec))


# The add-customer flow is too long for random walks to reach often, so it is an explicit example.
ADD_NASIR = [_say(t) for t in ("Nasir 500 টাকা বাকি নিল", "হ্যাঁ", "নতুন", "হ্যাঁ", "হ্যাঁ")]
CREDIT_THEN_YES = [_say("করিম ৫০০ টাকা বাকি নিল"), _say("হ্যাঁ")]


def _customer_text(spec: Spec, text: str) -> str:
    words = text.split() or [""]
    return (spec.name, words[spec.word % len(words)], spec.noise)[spec.pick]


class _PlanModel:
    def __init__(self) -> None:
        self.turn: Turn | None = None
        self._used = 0

    def start(self, turn: Turn) -> None:
        self.turn, self._used = turn, 0

    def read_intent(self, text: str, attempt: Attempt) -> IntentProposal:
        assert self.turn is not None
        if self._used >= len(self.turn.specs):
            raise ModelUnavailable()
        spec = self.turn.specs[self._used]
        self._used += 1
        return IntentProposal(spec.intent, _customer_text(spec, text), spec.amount_text, Tier.LLM)


def with_amount_text(plan: list[Turn], amount_text: str) -> list[Turn]:
    return [
        replace(t, specs=tuple(replace(s, amount_text=amount_text) for s in t.specs)) for t in plan
    ]


def run(plan: list[Turn]) -> list[Step]:
    store, clock, model = InMemoryKhata(), FixedClock(NOON), _PlanModel()
    seeded(store, *SEEDED)
    shop = make_shop(model, store, clock=clock)
    session, steps = Session(), []
    for turn in plan:
        clock.advance(turn.advance_s)
        model.start(turn)
        before = store.load().khata
        awaited = isinstance(session.dialogue, AwaitingYesNo)
        reply = take_message(Message(turn.text), session, shop)
        session = reply.session
        after = store.load().khata
        steps.append(Step(turn.text, normalize(turn.text), awaited, before, after, reply.text))
    return steps


def roster_ids() -> frozenset[str]:
    return frozenset(c.id for c in ROSTER)

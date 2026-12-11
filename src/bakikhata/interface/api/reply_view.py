"""A Turn as the JSON the page reads, and the tap buttons that fit the dialogue state."""

from typing import Final

from bakikhata.domain.conversation.dialogue import AwaitingField, AwaitingYesNo, DialogueState
from bakikhata.domain.conversation.draft import AskField
from bakikhata.domain.conversation.replies import DID_YOU_SAY
from bakikhata.domain.conversation.replies_changes import did_you_say
from bakikhata.interface.api.conversation import Turn, Unheard
from bakikhata.interface.api.schemas import ReplyOut, WhyOut

YES_NO: Final = ("হ্যাঁ", "না")
CATEGORIES: Final = ("নতুন", "নিয়মিত")  # "নতুন" first: the default
_YES_NO_FIELDS: Final = frozenset({AskField.NEW_CUSTOMER, AskField.CONFIRM_NAME})


def choices_for(state: DialogueState) -> tuple[str, ...]:
    if isinstance(state, AwaitingYesNo):
        return YES_NO
    if isinstance(state, AwaitingField):
        if state.field in _YES_NO_FIELDS:
            return YES_NO
        if state.field is AskField.CATEGORY:
            return CATEGORIES
    return ()


def _text(turn: Turn) -> str:
    """A voice read-back always shows what was heard: the session's prefix is not in Reply.text."""
    text = turn.reply.text
    reading_back = isinstance(turn.reply.session.dialogue, AwaitingYesNo)
    if turn.heard and reading_back and not text.startswith(DID_YOU_SAY):
        return did_you_say(turn.heard, text)
    return text


def reply_out(turn: Turn | Unheard) -> ReplyOut:
    if isinstance(turn, Unheard):
        why = WhyOut(tier=None, guards=[], customer_source=None, model_failure=None, elapsed_ms=0)
        return ReplyOut(behaviour="ask", text=turn.text, choices=[], turn=turn.token, why=why)
    reply = turn.reply
    why = WhyOut(
        tier=reply.why.tier.value if reply.why.tier is not None else None,
        guards=list(reply.why.guards),
        customer_source=reply.why.customer_source,
        model_failure=reply.why.model_failure,
        elapsed_ms=turn.elapsed_ms,
    )
    return ReplyOut(
        behaviour=reply.behaviour.value,
        text=_text(turn),
        choices=list(choices_for(reply.session.dialogue)),
        turn=turn.token,
        heard=turn.heard,
        notice=reply.notice,
        why=why,
    )

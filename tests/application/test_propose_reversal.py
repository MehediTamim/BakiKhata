"""propose_reversal(): undo and correction proposals, read back before any write."""

from datetime import timedelta

from bakikhata.application.asking import awaiting_yes  # noqa: F401  (the read-back goes through it)
from bakikhata.application.propose_reversal import propose_reversal
from bakikhata.application.session import Message, Reply, request_for
from bakikhata.domain.conversation.behaviour import Behaviour
from bakikhata.domain.conversation.dialogue import AwaitingYesNo, Idle
from bakikhata.domain.conversation.draft import AskField, Correction, Undo
from bakikhata.domain.conversation.intent import Intent, IntentProposal
from bakikhata.domain.conversation.reading import read
from bakikhata.domain.conversation.replies import HANDOFF, NOTHING_TODAY, ask
from bakikhata.domain.conversation.replies_changes import no_matching_entry
from bakikhata.domain.customers.customer import CustomerId
from bakikhata.domain.khata.entry import EntryId, Tier
from bakikhata.domain.money import Taka
from tests.application.shop_fixtures import (
    CHOTO_RAHIM,
    CREDIT,
    FATEMA,
    KARIM,
    NOON,
    PAYMENT,
    make_shop,
    seeded,
)

_AGO = timedelta(minutes=5)


def _run(text: str, intent: Intent, *rows: tuple[CustomerId, object, int, object]) -> Reply:
    shop = make_shop()
    khata = seeded(shop.store, *rows)  # type: ignore[arg-type]
    request = request_for(Message(text), shop, khata)
    proposal = IntentProposal(intent, "", "", Tier.LLM)
    return propose_reversal(request, read(text, intent), proposal)


def _target_of(reply: Reply) -> EntryId:
    state = reply.session.dialogue
    assert isinstance(state, AwaitingYesNo)
    assert isinstance(state.draft.proposal, Undo | Correction)
    return state.draft.proposal.target


def test_undo_reads_back_the_newest_without_a_time() -> None:
    reply = _run(
        "শেষেরটা বাদ দাও",
        Intent.UNDO_LAST,
        (KARIM, CREDIT, 200, NOON - 2 * _AGO),
        (FATEMA, CREDIT, 350, NOON - _AGO),
    )
    assert reply.behaviour is Behaviour.DO
    assert "১১:৫৫" not in reply.text
    assert "ফাতেমার" in reply.text
    assert reply.text == reply.session.prompt
    assert _target_of(reply)
    assert reply.label.intent is Intent.UNDO_LAST
    assert reply.label.amount is None


def test_undo_named_customer() -> None:
    reply = _run(
        "করিমের টা বাদ দাও",
        Intent.UNDO_LAST,
        (KARIM, CREDIT, 200, NOON - 2 * _AGO),
        (FATEMA, CREDIT, 350, NOON - _AGO),
    )
    assert "করিমের" in reply.text
    state = reply.session.dialogue
    assert isinstance(state, AwaitingYesNo)
    assert state.draft.proposal == Undo(_target_of(reply))
    assert "২০০" in reply.text


def test_ambiguous_customer_asks_which() -> None:
    reply = _run("রহিমের টা বাদ দাও", Intent.UNDO_LAST, (CHOTO_RAHIM, CREDIT, 100, NOON - _AGO))
    assert reply.behaviour is Behaviour.ASK
    assert reply.label.ask_for is AskField.WHICH_CUSTOMER
    assert reply.session.dialogue == Idle()
    assert reply.text.startswith(ask(AskField.WHICH_CUSTOMER))


def test_undo_with_nothing_today_says_so() -> None:
    reply = _run("undo", Intent.UNDO_LAST, (KARIM, CREDIT, 200, NOON - timedelta(days=1)))
    assert (reply.behaviour, reply.text) == (Behaviour.DO, NOTHING_TODAY)
    assert reply.session.dialogue == Idle()


def test_earlier_day_hands_off() -> None:
    reply = _run("kalker entry ta cancel koro", Intent.UNDO_LAST, (KARIM, CREDIT, 200, NOON - _AGO))
    assert (reply.behaviour, reply.text) == (Behaviour.HANDOFF, HANDOFF)
    assert reply.session.dialogue == Idle()
    assert reply.label.intent is Intent.UNDO_LAST
    assert reply.label.amount is None


def test_undo_of_payment_is_not_limit_checked() -> None:
    # Karim owes 5000 (the regular limit) after the undo of a payment of 100 is applied.
    reply = _run(
        "undo",
        Intent.UNDO_LAST,
        (KARIM, CREDIT, 5000, NOON - 3 * _AGO),
        (KARIM, PAYMENT, 100, NOON - _AGO),
    )
    assert reply.behaviour is Behaviour.DO
    assert isinstance(reply.session.dialogue, AwaitingYesNo)


def test_correction_to_same_amount_asks() -> None:
    reply = _run("last ta 200 hobe", Intent.CORRECT_LAST, (KARIM, CREDIT, 200, NOON - _AGO))
    assert reply.behaviour is Behaviour.ASK
    assert reply.label.ask_for is AskField.AMOUNT
    assert reply.session.dialogue == Idle()


def test_correction_without_a_new_amount_asks() -> None:
    reply = _run("ভুল হয়েছে", Intent.CORRECT_LAST, (KARIM, CREDIT, 200, NOON - _AGO))
    assert (reply.behaviour, reply.label.ask_for) == (Behaviour.ASK, AskField.AMOUNT)


def test_correction_over_limit_after_reversal_refuses() -> None:
    reply = _run(
        "last ta 6000 hobe",
        Intent.CORRECT_LAST,
        (KARIM, CREDIT, 2000, NOON - _AGO),
    )
    assert reply.behaviour is Behaviour.REFUSE
    assert "৫,০০০" in reply.text
    assert "৬,০০০" in reply.text
    assert reply.session.dialogue == Idle()


def test_correction_reads_back_old_and_new() -> None:
    reply = _run("last ta 600 hobe", Intent.CORRECT_LAST, (KARIM, CREDIT, 500, NOON - _AGO))
    assert reply.behaviour is Behaviour.DO
    assert "৫০০" in reply.text
    assert "৬০০" in reply.text
    assert reply.label.amount == Taka(600)
    assert reply.session.prompt == reply.text
    state = reply.session.dialogue
    assert isinstance(state, AwaitingYesNo)
    assert state.draft.proposal == Correction(_target_of(reply), Taka(600))


def test_correction_with_two_matches_reads_back_the_newest_time() -> None:
    reply = _run(
        "রহিমের ৮০০ ভুল, ৬০০ হবে".replace("রহিমের", "করিমের"),
        Intent.CORRECT_LAST,
        (KARIM, CREDIT, 800, NOON - 3 * _AGO),
        (KARIM, CREDIT, 800, NOON - _AGO),
    )
    assert reply.behaviour is Behaviour.DO
    assert "১১:৫৫" in reply.text


def test_correction_without_match_says_not_found() -> None:
    reply = _run("৮০০ ভুল, ৬০০ হবে", Intent.CORRECT_LAST, (KARIM, CREDIT, 500, NOON - _AGO))
    assert (reply.behaviour, reply.text) == (Behaviour.DO, no_matching_entry(Taka(800)))


def test_correction_of_overpaying_payment_confirms_in_the_read_back() -> None:
    reply = _run(
        "last ta 900 hobe",
        Intent.CORRECT_LAST,
        (KARIM, CREDIT, 500, NOON - 3 * _AGO),
        (KARIM, PAYMENT, 300, NOON - _AGO),
    )
    assert reply.behaviour is Behaviour.ASK
    assert reply.label.ask_for is AskField.CONFIRM_OVERPAYMENT
    assert reply.text.startswith(ask(AskField.CONFIRM_OVERPAYMENT))
    assert isinstance(reply.session.dialogue, AwaitingYesNo)

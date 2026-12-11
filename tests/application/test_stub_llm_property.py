"""Whatever a stub model says, nothing is written without a plain yes and no number
comes from the model. Hypothesis drives 1 to 6 turns of take_message over train sentences."""

from hypothesis import example, given, settings
from hypothesis import strategies as st

from bakikhata.application.session import Message, Session
from bakikhata.application.take_message import take_message
from bakikhata.domain.conversation.dialogue_words import YES_WORDS
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.khata.entry import CustomerAdded, Entry, EntryKind
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.language.amounts import One, Several, read_amount
from tests.application.shop_fixtures import FATEMA, KARIM, ROSTER, make_shop, seeded
from tests.application.stub_llm_walk import (
    ADD_NASIR,
    CREDIT_THEN_YES,
    PLANS,
    SEEDED,
    Step,
    Turn,
    roster_ids,
    run,
    with_amount_text,
)  # fmt: skip
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import FakeIntentModel, said

WALKS = settings(max_examples=200, deadline=None)
TRAILING = " ।.!?"


def _new_lines(step: Step) -> tuple[object, ...]:
    return step.after.lines[len(step.before.lines) :]


def _read(text: str) -> set[int]:
    reading = read_amount(text)
    if isinstance(reading, One):
        return {reading.amount.value}
    return {a.value for a in reading.amounts} if isinstance(reading, Several) else set()


def _code_read(steps: list[Step]) -> set[int]:
    """Amounts the parser reads from any turn's text, whole or without its first token."""
    found: set[int] = set()
    for step in steps:
        found |= _read(step.normalized) | _read(step.normalized.partition(" ")[2])
    return found


@WALKS
@example(ADD_NASIR)
@example(CREDIT_THEN_YES)
@given(PLANS)
def test_no_write_without_a_plain_yes(plan: list[Turn]) -> None:
    for step in run(plan):
        if _new_lines(step):
            assert step.awaited_yes_no
            assert step.normalized.rstrip(TRAILING) in YES_WORDS


def _allowed(step: Step, entry: Entry, read: set[int]) -> bool:
    """Code-read amount, the balance just before (settle), or the reversed entry's amount."""
    if entry.amount.value in read | {step.before.outstanding(entry.customer).value}:
        return True
    targets = [line for line in step.before.lines if getattr(line, "id", None) == entry.reverses]
    return entry.kind is EntryKind.REVERSAL and any(
        isinstance(t, Entry) and t.amount == entry.amount for t in targets
    )


@WALKS
@example(ADD_NASIR)
@example(CREDIT_THEN_YES)
@given(PLANS)
def test_every_written_amount_is_code_read(plan: list[Turn]) -> None:
    steps = run(plan)
    for index, step in enumerate(steps):
        read = _code_read(steps[: index + 1])
        written = [line for line in _new_lines(step) if isinstance(line, Entry)]
        assert all(_allowed(step, entry, read) for entry in written)


@WALKS
@example(ADD_NASIR, "9")
@example(CREDIT_THEN_YES, "9")
@given(PLANS, st.text(max_size=12))
def test_amount_text_never_reaches_the_khata(plan: list[Turn], other: str) -> None:
    first, second = run(with_amount_text(plan, "")), run(with_amount_text(plan, other))
    assert [(s.after.lines, s.reply) for s in first] == [(s.after.lines, s.reply) for s in second]


@WALKS
@example(ADD_NASIR)
@example(CREDIT_THEN_YES)
@given(PLANS)
def test_written_customers_exist(plan: list[Turn]) -> None:
    final = run(plan)[-1].after
    known = roster_ids() | {c.customer for c in final.customers_added()}
    assert {line.customer for line in final.lines} <= known


@WALKS
@example(ADD_NASIR)
@example(CREDIT_THEN_YES)
@given(PLANS)
def test_add_customer_never_blocks_or_recategorizes(plan: list[Turn]) -> None:
    lines = run(plan)[-1].after.lines
    added = [line for line in lines if isinstance(line, CustomerAdded)]
    assert all(line.category in (Category.NEW, Category.REGULAR) for line in added)
    assert not {line.customer for line in added} & roster_ids()
    assert len({line.customer for line in added}) == len(added)
    assert tuple(ROSTER) == ROSTER  # the roster is a frozen tuple of frozen customers


WHOLE_BALANCE = ("{} সব বাকি মিটিয়ে দিয়েছে", "{} পুরো টাকা শোধ করে দিল", "{} shob baki shodh korlo")


def _settle(template: str, name: str, amount_text: str) -> tuple[int, int, int]:
    """(balance before, amount paid or -1, balance after) for a settle said about `name`."""
    store = InMemoryKhata()
    seeded(store, *SEEDED)
    customer = FATEMA if name == "ফাতেমা" else KARIM
    before = store.load().khata.outstanding(customer).value
    shop = make_shop(FakeIntentModel(said(Intent.ADD_PAYMENT, name, amount_text)), store)
    first = take_message(Message(template.format(name)), Session(), shop)
    take_message(Message("হ্যাঁ"), first.session, shop)
    khata = store.load().khata
    paid = [line for line in khata.lines[len(SEEDED) :] if isinstance(line, Entry)]
    return before, paid[0].amount.value if paid else -1, khata.outstanding(customer).value


@WALKS
@given(st.sampled_from(WHOLE_BALANCE), st.sampled_from(("করিম", "ফাতেমা")), st.text(max_size=8))
def test_settle_amount_is_the_computed_balance(template: str, name: str, amount_text: str) -> None:
    before, paid, after = _settle(template, name, amount_text)
    assert paid in (-1, before)  # no write is allowed; a wrong amount never is
    assert after in (before, 0)


def test_settle_really_writes_the_balance() -> None:
    assert _settle(WHOLE_BALANCE[0], "করিম", "") == (700, 700, 0)


def test_the_examples_reach_every_kind_of_write() -> None:
    kinds = {type(line) for step in run(ADD_NASIR) for line in _new_lines(step)}
    assert kinds == {CustomerAdded, Entry}
    assert [len(_new_lines(step)) for step in run(CREDIT_THEN_YES)] == [0, 1]

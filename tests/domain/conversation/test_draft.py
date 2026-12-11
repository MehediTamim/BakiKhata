"""Tests for ConfirmedDraft as a sealed value: equal, hashable, readable, never copied with changes.
A changed copy would carry a draft nobody heard read back, so replace and writes must fail."""

import dataclasses
from datetime import timedelta
from typing import Any

import pytest

from bakikhata.domain.conversation.draft import ConfirmedDraft
from tests.domain.conversation.dialogue_builders import ASKED, DRAFT, UNDO

LATER = ASKED + timedelta(seconds=5)


def test_confirmed_draft_exposes_draft_and_confirmed_at() -> None:
    confirmed = ConfirmedDraft(DRAFT, LATER)
    assert (confirmed.draft, confirmed.confirmed_at) == (DRAFT, LATER)


def test_confirmed_drafts_compare_and_hash_by_value() -> None:
    assert ConfirmedDraft(DRAFT, LATER) == ConfirmedDraft(DRAFT, LATER)
    assert ConfirmedDraft(DRAFT, LATER) != ConfirmedDraft(UNDO, LATER)
    assert ConfirmedDraft(DRAFT, LATER) != ConfirmedDraft(DRAFT, ASKED)
    assert ConfirmedDraft(DRAFT, LATER) != (DRAFT, LATER)
    assert len({ConfirmedDraft(DRAFT, LATER), ConfirmedDraft(DRAFT, LATER)}) == 1


def test_confirmed_draft_repr_names_its_parts() -> None:
    text = repr(ConfirmedDraft(DRAFT, LATER))
    assert text.startswith("ConfirmedDraft(draft=Draft(")
    assert "confirmed_at=datetime.datetime(2026, 12, 11, 12, 0, 5" in text


def test_confirmed_draft_cannot_be_replaced() -> None:
    confirmed = ConfirmedDraft(DRAFT, LATER)
    with pytest.raises(TypeError):
        dataclasses.replace(confirmed, draft=UNDO)  # type: ignore[type-var]
    # copy.replace (Python 3.13) works only through __replace__; there must be none.
    assert not hasattr(confirmed, "__replace__")


@pytest.mark.parametrize("name", ["draft", "confirmed_at", "_draft", "_confirmed_at", "other"])
def test_confirmed_draft_is_read_only(name: str) -> None:
    confirmed = ConfirmedDraft(DRAFT, LATER)
    with pytest.raises(AttributeError):
        setattr(confirmed, name, UNDO)
    with pytest.raises(AttributeError):
        delattr(confirmed, name)
    assert confirmed.draft == DRAFT


def test_confirmed_draft_cannot_be_subclassed() -> None:
    with pytest.raises(TypeError):

        class Forged(ConfirmedDraft):
            pass


@pytest.mark.parametrize(
    "confidence",
    [float("nan"), float("inf"), -0.1, 1.1, 1, True],
    ids=["nan", "inf", "negative", "above-one", "int", "bool"],
)
def test_draft_refuses_bad_confidence(confidence: Any) -> None:
    with pytest.raises(ValueError, match="confidence"):
        dataclasses.replace(DRAFT, confidence=confidence)


@pytest.mark.parametrize("confidence", [None, 0.0, 1.0, 0.73])
def test_draft_accepts_none_or_a_unit_float(confidence: float | None) -> None:
    assert dataclasses.replace(DRAFT, confidence=confidence).confidence == confidence

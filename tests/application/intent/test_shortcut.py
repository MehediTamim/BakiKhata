"""Tests for the embedding shortcut rule: features from neighbours, then thresholds.
Direction for an entry comes from the lexicon only."""

import pytest

from bakikhata.application.intent.shortcut import Features, features, shortcut_intent
from bakikhata.domain.conversation.intent import Intent
from bakikhata.domain.settings import RouterSettings
from tests.fakes.example_index import neighbour

ON = RouterSettings(shortcut_min_top1=0.8, shortcut_min_margin=0.05)
CREDIT = "করিম ৫০০ টাকা বাকি নিল"
PAYMENT = "করিম ৫০০ টাকা জমা দিল"


def test_features_merge_credit_and_payment() -> None:
    found = features(
        (
            neighbour(Intent.ADD_CREDIT, 0.90),
            neighbour(Intent.ADD_PAYMENT, 0.88),
            neighbour(Intent.BALANCE, 0.70),
        )
    )
    assert found is not None and found.label == "entry"
    assert found.top1 == pytest.approx(0.90) and found.margin == pytest.approx(0.20)


def test_features_when_all_share_a_label() -> None:
    found = features((neighbour(Intent.BALANCE, 0.9), neighbour(Intent.BALANCE, 0.8)))
    assert found == Features("balance", 0.9, pytest.approx(0.1))  # type: ignore[arg-type]
    assert features(()) is None


def _found(label: str, top1: float = 0.9, margin: float = 0.2) -> Features:
    return Features(label, top1, margin)


CASES = {
    "credit": (_found("entry"), CREDIT, Intent.ADD_CREDIT),
    "payment": (_found("entry"), PAYMENT, Intent.ADD_PAYMENT),
    "no_direction": (_found("entry"), "করিম ৫০০", None),
    "balance": (_found("balance"), CREDIT, Intent.BALANCE),
    "add_customer": (_found("add_customer"), CREDIT, None),
    "low_top1": (_found("balance", top1=0.79), CREDIT, None),
    "low_margin": (_found("balance", margin=0.04), CREDIT, None),
}


@pytest.mark.parametrize("name", CASES)
def test_shortcut_intent(name: str) -> None:
    found, text, expected = CASES[name]
    assert shortcut_intent(found, text, ON) is expected


@pytest.mark.parametrize("name", CASES)
def test_shortcut_is_off_by_default(name: str) -> None:
    found, text, _ = CASES[name]
    assert shortcut_intent(found, text, RouterSettings()) is None

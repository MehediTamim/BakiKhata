"""Write one confirmed draft: load, check, record, append, all under the write lock.
A conflict is retried once; a draft id already written is a quiet success, not a second line."""

from dataclasses import dataclass

from bakikhata.application.errors import KhataConflict, KhataWriteFailed
from bakikhata.application.session import Shop
from bakikhata.domain.conversation.draft import ConfirmedDraft, Correction, Undo
from bakikhata.domain.khata import queries
from bakikhata.domain.khata.entry import Line
from bakikhata.domain.khata.khata import Khata


@dataclass(frozen=True, slots=True)
class Written:
    khata: Khata
    lines: tuple[Line, ...]


@dataclass(frozen=True, slots=True)
class AlreadyWritten:
    khata: Khata


@dataclass(frozen=True, slots=True)
class TargetGone:
    """The entry to undo or correct is no longer open today (reversed, or the day ended)."""


def commit(confirmed: ConfirmedDraft, shop: Shop) -> Written | AlreadyWritten | TargetGone:
    with shop.write_lock:
        try:
            return _once(confirmed, shop)
        except KhataConflict:
            return _again(confirmed, shop)


def _again(confirmed: ConfirmedDraft, shop: Shop) -> Written | AlreadyWritten | TargetGone:
    try:
        return _once(confirmed, shop)
    except KhataConflict as conflict:
        raise KhataWriteFailed("the khata changed twice while writing") from conflict


def _once(confirmed: ConfirmedDraft, shop: Shop) -> Written | AlreadyWritten | TargetGone:
    khata = shop.store.load().khata
    # Checked before the target: a double tap of an undo must say written, not gone.
    if any(line.draft_id == confirmed.draft.id for line in khata.lines):
        return AlreadyWritten(khata)
    if not _target_open(khata, confirmed, shop):
        return TargetGone()
    updated, lines = khata.record(confirmed, shop.tz)
    shop.store.append(lines)
    return Written(updated, lines)


def _target_open(khata: Khata, confirmed: ConfirmedDraft, shop: Shop) -> bool:
    proposal = confirmed.draft.proposal
    if not isinstance(proposal, Undo | Correction):
        return True
    open_now = queries.open_today(khata.lines, confirmed.confirmed_at, shop.tz)
    return any(entry.id == proposal.target for entry in open_now)

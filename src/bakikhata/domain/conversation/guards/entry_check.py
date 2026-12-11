"""What a draft guard needs to judge one complete entry: the entry, the customer's category and
balance, the khata for recent entries, and the time."""

from dataclasses import dataclass
from datetime import datetime

from bakikhata.domain.conversation.draft import NewEntry
from bakikhata.domain.khata.khata import Khata
from bakikhata.domain.khata.policy import Category
from bakikhata.domain.money import Taka


@dataclass(frozen=True, slots=True)
class EntryCheck:
    entry: NewEntry
    category: Category
    outstanding: Taka  # before this entry; for a correction, after the reversal
    khata: Khata
    now: datetime

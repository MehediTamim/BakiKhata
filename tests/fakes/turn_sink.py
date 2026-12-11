"""A TurnSink that remembers every record, for route tests."""

from bakikhata.interface.api.turns import TurnRecord


class RecordingSink:
    def __init__(self) -> None:
        self.records: list[TurnRecord] = []

    def __call__(self, record: TurnRecord) -> None:
        self.records.append(record)

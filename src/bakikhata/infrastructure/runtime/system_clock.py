"""The real clock, always aware and in the shop's zone.
Composition passes ZoneInfo(settings.timezone); the undo day boundary depends on it."""

from datetime import datetime, tzinfo


class SystemClock:
    def __init__(self, tz: tzinfo) -> None:
        self._tz = tz

    def now(self) -> datetime:
        return datetime.now(self._tz)

from datetime import UTC, datetime, timedelta


class FakeUtcClock:
    """Controllable UTC clock: time only moves when the test advances it."""

    def __init__(self, now: datetime | None = None) -> None:
        self._now = now or datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta

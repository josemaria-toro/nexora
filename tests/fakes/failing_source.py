from typing import override

from nexora.configuration import BaseSource, Entry


class FailingSource(BaseSource):
    """Source that fails with an arbitrary error carrying a recognisable text."""

    def __init__(self, error: Exception) -> None:
        self._error = error

    @property
    @override
    def name(self) -> str:
        return "failing source"

    @override
    async def load(self) -> list[Entry]:
        raise self._error

import pytest

from nexora.configuration import BaseSource, Entry


class IncompleteSource(BaseSource):
    """Source that implements only some of the members."""

    @property
    def name(self) -> str:
        return "incomplete"


class CompleteSource(IncompleteSource):
    """Source that implements every member."""

    async def load(self) -> list[Entry]:
        return []


def test_the_contract_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        BaseSource()  # type: ignore[abstract]


def test_a_subclass_must_implement_every_member() -> None:
    with pytest.raises(TypeError):
        IncompleteSource()  # type: ignore[abstract]


def test_the_contract_declares_the_name_and_the_load() -> None:
    assert BaseSource.__abstractmethods__ == {"load", "name"}


async def test_a_complete_subclass_can_be_used() -> None:
    source = CompleteSource()

    assert source.name == "incomplete"
    assert await source.load() == []

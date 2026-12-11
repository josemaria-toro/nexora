import pytest

from nexora.configuration import BaseConfigurationProvider


class IncompleteProvider(BaseConfigurationProvider):
    """Provider that implements only some of the operations."""

    def get_value(  # type: ignore[override]
        self, key: str, value_type: type = str
    ) -> object:
        return key


class CompleteProvider(IncompleteProvider):
    """Provider that implements every operation."""

    def get_secret(  # type: ignore[override]
        self, key: str, value_type: type = str
    ) -> object:
        return key


def test_the_contract_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        BaseConfigurationProvider()


def test_a_subclass_must_implement_every_operation() -> None:
    with pytest.raises(TypeError):
        IncompleteProvider()


def test_the_contract_declares_the_two_operations() -> None:
    assert BaseConfigurationProvider.__abstractmethods__ == {"get_secret", "get_value"}


def test_a_complete_subclass_can_be_instantiated() -> None:
    assert CompleteProvider().get_value("a") == "a"

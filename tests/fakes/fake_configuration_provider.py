from collections.abc import Mapping
from typing import overload, override

from nexora.configuration import BaseConfigurationProvider
from nexora.errors import NotFoundError


class FakeConfigurationProvider(BaseConfigurationProvider):
    """Configuration provider of the tests that reads from two dictionaries."""

    def __init__(
        self,
        values: Mapping[str, str] | None = None,
        secrets: Mapping[str, str] | None = None,
    ) -> None:
        self._values = dict(values or {})
        self._secrets = dict(secrets or {})

    @overload
    def get_secret(self, key: str) -> str: ...

    @overload
    def get_secret[T](self, key: str, value_type: type[T]) -> T: ...

    @override
    def get_secret(self, key: str, value_type: type = str) -> object:
        if key not in self._secrets:
            raise NotFoundError("The secret was not found")
        return value_type(self._secrets[key])

    @overload
    def get_value(self, key: str) -> str: ...

    @overload
    def get_value[T](self, key: str, value_type: type[T]) -> T: ...

    @override
    def get_value(self, key: str, value_type: type = str) -> object:
        if key not in self._values:
            raise NotFoundError("The key was not found")
        return value_type(self._values[key])

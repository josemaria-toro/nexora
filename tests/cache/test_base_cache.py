from datetime import timedelta

import pytest

from nexora.cache.base_cache import BaseCache


class IncompleteCache(BaseCache):
    """Cache that implements only some of the operations."""

    async def add(self, key: str, value: object, ttl: timedelta | None = None) -> None:
        return None


def test_the_contract_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        BaseCache()  # type: ignore[abstract]


def test_a_subclass_must_implement_every_operation() -> None:
    with pytest.raises(TypeError):
        IncompleteCache()  # type: ignore[abstract]


def test_the_contract_declares_the_four_operations() -> None:
    assert BaseCache.__abstractmethods__ == {"add", "set", "get", "remove"}

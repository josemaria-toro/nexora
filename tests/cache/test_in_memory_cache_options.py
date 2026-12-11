from dataclasses import FrozenInstanceError
from datetime import timedelta

import pytest

from nexora.cache.in_memory.in_memory_cache_options import InMemoryCacheOptions
from nexora.errors import BaseError, ConfigurationError


def test_creates_the_options_with_valid_values() -> None:
    options = InMemoryCacheOptions(
        max_items=100,
        default_ttl=timedelta(seconds=60),
        cleanup_interval=timedelta(seconds=10),
    )

    assert options.max_items == 100
    assert options.default_ttl == timedelta(seconds=60)
    assert options.cleanup_interval == timedelta(seconds=10)


def test_options_are_immutable() -> None:
    options = InMemoryCacheOptions(1, timedelta(seconds=1), timedelta(seconds=1))

    with pytest.raises(FrozenInstanceError):
        options.max_items = 2  # type: ignore[misc]


@pytest.mark.parametrize("max_items", [0, -1])
def test_rejects_a_maximum_below_one(max_items: int) -> None:
    with pytest.raises(ConfigurationError) as caught:
        InMemoryCacheOptions(max_items, timedelta(seconds=1), timedelta(seconds=1))

    assert isinstance(caught.value, BaseError)
    assert "max_items" in caught.value.message


@pytest.mark.parametrize("duration", [timedelta(0), timedelta(seconds=-1)])
def test_rejects_a_default_ttl_that_is_not_positive(duration: timedelta) -> None:
    with pytest.raises(ConfigurationError, match="default_ttl"):
        InMemoryCacheOptions(1, duration, timedelta(seconds=1))


@pytest.mark.parametrize("duration", [timedelta(0), timedelta(seconds=-1)])
def test_rejects_a_cleanup_interval_that_is_not_positive(duration: timedelta) -> None:
    with pytest.raises(ConfigurationError, match="cleanup_interval"):
        InMemoryCacheOptions(1, timedelta(seconds=1), duration)

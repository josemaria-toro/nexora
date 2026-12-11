import builtins
from datetime import timedelta

import pytest

from nexora.cache import BaseCache, InMemoryCache, InMemoryCacheOptions
from nexora.errors import ConflictError, NotFoundError, TypeCastError
from tests.fakes.fake_clock import FakeClock


def make_cache(
    clock: FakeClock, max_items: int = 10, default_ttl_seconds: float = 60
) -> InMemoryCache:
    options = InMemoryCacheOptions(
        max_items=max_items,
        default_ttl=timedelta(seconds=default_ttl_seconds),
        cleanup_interval=timedelta(seconds=10),
    )
    return InMemoryCache(options, clock)


def test_the_in_memory_cache_fulfils_the_contract() -> None:
    cache: BaseCache = make_cache(FakeClock())

    assert isinstance(cache, BaseCache)


async def test_adds_and_gets_a_new_element() -> None:
    cache = make_cache(FakeClock())

    await cache.add("key", "value")

    assert await cache.get("key", str) == "value"


async def test_adding_an_existing_key_raises_a_conflict_and_keeps_the_element() -> None:
    cache = make_cache(FakeClock())
    await cache.add("key", "first")

    with pytest.raises(ConflictError):
        await cache.add("key", "second")

    assert await cache.get("key", str) == "first"


async def test_adding_under_an_expired_key_replaces_the_element() -> None:
    clock = FakeClock()
    cache = make_cache(clock)
    await cache.add("key", "old")
    clock.advance(60)

    await cache.add("key", "new")

    assert await cache.get("key", str) == "new"


async def test_an_element_expires_with_the_default_time_to_live() -> None:
    clock = FakeClock()
    cache = make_cache(clock, default_ttl_seconds=60)
    await cache.add("key", "value")

    clock.advance(59.9)
    assert await cache.get("key", str) == "value"
    clock.advance(0.1)

    with pytest.raises(NotFoundError):
        await cache.get("key", str)


async def test_an_element_expires_with_its_own_time_to_live() -> None:
    clock = FakeClock()
    cache = make_cache(clock, default_ttl_seconds=60)
    await cache.add("key", "value", timedelta(seconds=5))

    clock.advance(4.9)
    assert await cache.get("key", str) == "value"
    clock.advance(0.1)

    with pytest.raises(NotFoundError):
        await cache.get("key", str)


@pytest.mark.parametrize("ttl", [timedelta(0), timedelta(seconds=-1)])
async def test_a_time_to_live_that_is_not_positive_is_rejected(
    ttl: timedelta,
) -> None:
    cache = make_cache(FakeClock())

    with pytest.raises(ValueError, match="time to live"):
        await cache.add("key", "value", ttl)

    with pytest.raises(NotFoundError):
        await cache.get("key", str)


async def test_a_full_cache_raises_overflow_and_keeps_its_elements() -> None:
    cache = make_cache(FakeClock(), max_items=2)
    await cache.add("a", 1)
    await cache.add("b", 2)

    with pytest.raises(OverflowError) as caught:
        await cache.add("c", 3)

    assert type(caught.value) is builtins.OverflowError
    assert await cache.get("a", int) == 1
    assert await cache.get("b", int) == 2
    with pytest.raises(NotFoundError):
        await cache.get("c", int)


async def test_expired_elements_free_room_for_new_ones() -> None:
    clock = FakeClock()
    cache = make_cache(clock, max_items=2)
    await cache.add("a", 1, timedelta(seconds=5))
    await cache.add("b", 2)
    clock.advance(5)

    await cache.add("c", 3)

    assert await cache.get("b", int) == 2
    assert await cache.get("c", int) == 3


async def test_removes_an_existing_element() -> None:
    cache = make_cache(FakeClock())
    await cache.add("key", "value")

    await cache.remove("key")

    with pytest.raises(NotFoundError):
        await cache.get("key", str)


async def test_removing_a_missing_key_raises_not_found() -> None:
    cache = make_cache(FakeClock())

    with pytest.raises(NotFoundError):
        await cache.remove("missing")


async def test_removing_an_expired_element_raises_not_found() -> None:
    clock = FakeClock()
    cache = make_cache(clock)
    await cache.add("key", "value")
    clock.advance(60)

    with pytest.raises(NotFoundError):
        await cache.remove("key")


async def test_get_returns_the_same_object_that_was_stored() -> None:
    cache = make_cache(FakeClock())
    stored = ["a", "b"]
    await cache.add("key", stored)

    assert await cache.get("key", list) is stored


async def test_getting_a_missing_key_raises_not_found() -> None:
    cache = make_cache(FakeClock())

    with pytest.raises(NotFoundError):
        await cache.get("missing", str)


async def test_getting_an_element_of_another_type_raises_and_keeps_it() -> None:
    cache = make_cache(FakeClock())
    await cache.add("key", "text")

    with pytest.raises(TypeCastError):
        await cache.get("key", int)

    assert await cache.get("key", str) == "text"

import builtins
from collections.abc import ItemsView
from datetime import timedelta

import pytest

from nexora.cache import BaseCache, InMemoryCache, InMemoryCacheOptions
from nexora.cache.in_memory.in_memory_cache_entry import InMemoryCacheEntry
from nexora.errors import ConflictError, NotFoundError, TypeCastError
from tests.fakes.fake_clock import FakeClock


class ScanSpy(dict[str, InMemoryCacheEntry]):
    """Entries dictionary that counts how many times it is iterated."""

    def __init__(self, entries: dict[str, InMemoryCacheEntry]) -> None:
        super().__init__(entries)
        self.count = 0

    def items(self) -> ItemsView[str, InMemoryCacheEntry]:  # type: ignore[override]
        self.count += 1
        return super().items()


def spy_on_scans(cache: InMemoryCache) -> ScanSpy:
    """Replace the entries of a cache with a spy and return it."""
    spy = ScanSpy(cache._entries)
    cache._entries = spy
    return spy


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


async def test_set_stores_a_new_element() -> None:
    cache = make_cache(FakeClock())

    await cache.set("key", "value")

    assert await cache.get("key", str) == "value"


async def test_set_replaces_a_live_element() -> None:
    cache = make_cache(FakeClock())
    await cache.add("key", "old")

    await cache.set("key", "new")

    assert await cache.get("key", str) == "new"


async def test_set_replaces_an_expired_element_with_a_new_time_to_live() -> None:
    clock = FakeClock()
    cache = make_cache(clock)
    await cache.set("key", "old", timedelta(seconds=5))
    clock.advance(5)

    await cache.set("key", "new")
    clock.advance(30)

    assert await cache.get("key", str) == "new"


async def test_set_refreshes_the_time_to_live() -> None:
    clock = FakeClock()
    cache = make_cache(clock)
    await cache.set("key", "old", timedelta(seconds=5))

    await cache.set("key", "new", timedelta(seconds=50))
    clock.advance(10)

    assert await cache.get("key", str) == "new"


async def test_set_on_a_full_cache_replaces_an_existing_key() -> None:
    cache = make_cache(FakeClock(), max_items=2)
    await cache.add("a", 1)
    await cache.add("b", 2)

    await cache.set("a", 10)

    assert await cache.get("a", int) == 10
    assert await cache.get("b", int) == 2


async def test_set_of_a_new_key_on_a_full_cache_overflows_and_keeps_elements() -> None:
    cache = make_cache(FakeClock(), max_items=2)
    await cache.add("a", 1)
    await cache.add("b", 2)

    with pytest.raises(OverflowError):
        await cache.set("c", 3)

    assert await cache.get("a", int) == 1
    assert await cache.get("b", int) == 2
    with pytest.raises(NotFoundError):
        await cache.get("c", int)


async def test_set_of_a_new_key_uses_the_room_of_expired_elements() -> None:
    clock = FakeClock()
    cache = make_cache(clock, max_items=1)
    await cache.add("a", 1, timedelta(seconds=5))
    clock.advance(5)

    await cache.set("b", 2)

    assert await cache.get("b", int) == 2


@pytest.mark.parametrize("seconds", [0, -1])
async def test_set_with_a_time_to_live_that_is_not_positive_keeps_the_element(
    seconds: float,
) -> None:
    cache = make_cache(FakeClock())
    await cache.set("key", "old")

    with pytest.raises(ValueError, match="time to live"):
        await cache.set("key", "new", timedelta(seconds=seconds))

    assert await cache.get("key", str) == "old"


async def test_a_full_cache_of_live_elements_is_not_rescanned_on_every_add() -> None:
    clock = FakeClock()
    cache = make_cache(clock, max_items=3)
    for key in "abc":
        await cache.add(key, 1)
    scans = spy_on_scans(cache)

    for _ in range(5):
        with pytest.raises(OverflowError):
            await cache.add("new", 1)

    assert scans.count == 0


async def test_the_scan_runs_once_the_earliest_expiry_is_reached() -> None:
    clock = FakeClock()
    cache = make_cache(clock, max_items=2)
    await cache.add("a", 1, timedelta(seconds=5))
    await cache.add("b", 2)
    scans = spy_on_scans(cache)

    clock.advance(5)
    await cache.add("c", 3)

    assert scans.count == 1
    assert await cache.get("c", int) == 3


async def test_the_scan_bound_is_tightened_after_a_scan() -> None:
    clock = FakeClock()
    cache = make_cache(clock, max_items=2)
    await cache.add("a", 1, timedelta(seconds=5))
    await cache.add("b", 2)
    clock.advance(5)
    await cache.add("c", 3)
    scans = spy_on_scans(cache)

    with pytest.raises(OverflowError):
        await cache.add("d", 4)

    assert scans.count == 0


async def test_removals_do_not_hide_expired_elements_from_the_purge() -> None:
    clock = FakeClock()
    cache = make_cache(clock, max_items=2)
    await cache.add("a", 1, timedelta(seconds=5))
    await cache.add("b", 2, timedelta(seconds=8))
    await cache.remove("a")
    clock.advance(8)

    await cache.add("c", 3)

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

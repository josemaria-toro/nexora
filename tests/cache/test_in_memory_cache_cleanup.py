import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta

import pytest

from nexora.cache import InMemoryCache, InMemoryCacheOptions
from nexora.errors import ConflictError, NotFoundError
from tests.fakes.fake_clock import FakeClock


def make_cache(clock: FakeClock) -> InMemoryCache:
    options = InMemoryCacheOptions(
        max_items=10,
        default_ttl=timedelta(seconds=60),
        cleanup_interval=timedelta(milliseconds=5),
    )
    return InMemoryCache(options, clock)


async def wait_until(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(2):
        # Polling is deliberate: the cache emits no event when a pass finishes.
        while not condition():  # noqa: ASYNC110
            await asyncio.sleep(0.002)


async def test_expired_elements_are_removed_periodically() -> None:
    clock = FakeClock()
    cache = make_cache(clock)
    await cache.add("a", 1, timedelta(seconds=5))
    await cache.add("b", 2)

    async with cache:
        clock.advance(5)
        # The cleanup is internal: check that the expired element is physically gone.
        await wait_until(lambda: len(cache._entries) == 1)

    assert await cache.get("b", int) == 2


async def test_stopping_the_cache_leaves_no_task_running() -> None:
    cache = make_cache(FakeClock())
    before = asyncio.all_tasks()

    async with cache:
        assert len(asyncio.all_tasks()) == len(before) + 1

    assert asyncio.all_tasks() == before


async def test_starting_an_already_started_cache_raises_a_conflict() -> None:
    cache = make_cache(FakeClock())

    async with cache:
        with pytest.raises(ConflictError):
            await cache.__aenter__()


async def test_a_stopped_cache_can_be_started_again() -> None:
    clock = FakeClock()
    cache = make_cache(clock)
    await cache.add("a", 1, timedelta(seconds=5))

    async with cache:
        pass
    async with cache:
        clock.advance(5)
        await wait_until(lambda: len(cache._entries) == 0)


async def test_stopping_a_cache_that_is_not_started_does_nothing() -> None:
    cache = make_cache(FakeClock())

    await cache.__aexit__(None, None, None)


async def test_a_failing_cleanup_pass_does_not_stop_the_next_one(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    cache = make_cache(FakeClock())
    calls: list[int] = []

    def failing_then_working() -> int:
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("boom")
        return 0

    monkeypatch.setattr(cache, "_purge_expired", failing_then_working)

    with caplog.at_level(logging.ERROR):
        async with cache:
            await wait_until(lambda: len(calls) >= 2)

    assert any("pass failed" in record.getMessage() for record in caplog.records)


async def test_the_operations_work_without_starting_the_cleanup() -> None:
    clock = FakeClock()
    cache = make_cache(clock)
    await cache.add("key", "value", timedelta(seconds=5))
    clock.advance(5)

    with pytest.raises(NotFoundError):
        await cache.get("key", str)

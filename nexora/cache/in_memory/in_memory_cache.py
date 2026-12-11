import asyncio
import logging
import math
import time
from collections.abc import Callable
from datetime import timedelta
from types import TracebackType
from typing import Self, override

from nexora.cache.base_cache import BaseCache
from nexora.cache.in_memory.in_memory_cache_entry import InMemoryCacheEntry
from nexora.cache.in_memory.in_memory_cache_options import InMemoryCacheOptions
from nexora.errors import ConflictError, NotFoundError, TypeCastError

logger = logging.getLogger(__name__)


class InMemoryCache(BaseCache):
    """Cache that keeps its elements in memory.

    Every element expires after its time to live and every operation treats an
    expired element as absent, so the cache is correct even if the background
    cleanup never runs. The cleanup only frees memory: it starts and stops with
    ``async with``. The cache runs in a single event loop and is not thread-safe.

    Keys are logged, so they must not contain secrets; values are never logged.

    Args:
        options: The options of the cache.
        clock: Function that returns the current time in seconds, monotonic. It
            is injectable so that tests control the time.
    """

    def __init__(
        self,
        options: InMemoryCacheOptions,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._options = options
        self._clock = clock
        self._entries: dict[str, InMemoryCacheEntry] = {}
        self._next_expiry = math.inf
        self._cleanup_task: asyncio.Task[None] | None = None

    async def __aenter__(self) -> Self:
        if self._cleanup_task is not None:
            logger.warning("Cache cleanup is already started")
            raise ConflictError("The cache is already started")
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        logger.info(
            "Cache cleanup started: interval=%s", self._options.cleanup_interval
        )
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        task, self._cleanup_task = self._cleanup_task, None
        if task is None:
            return
        task.cancel()
        # The cancellation of the cleanup task is collected here; a cancellation of
        # the caller is not hidden because gather propagates it.
        await asyncio.gather(task, return_exceptions=True)
        logger.info("Cache cleanup stopped")

    @override
    async def add(self, key: str, value: object, ttl: timedelta | None = None) -> None:
        effective_ttl = self._resolve_ttl(key, ttl)
        logger.debug("Adding element: key=%s ttl=%s", key, effective_ttl)
        if self._find_live(key) is not None:
            logger.warning("Business rule violated (key must be unique): key=%s", key)
            raise ConflictError(f"The key already exists: key={key}")
        self._store(key, value, effective_ttl)
        logger.debug("Element added: key=%s", key)

    @override
    async def get[T](self, key: str, expected_type: type[T]) -> T:
        logger.debug("Getting element: key=%s expected=%s", key, expected_type)
        entry = self._find_live(key)
        if entry is None:
            logger.debug("Element not found: key=%s", key)
            raise NotFoundError(f"The key does not exist or has expired: key={key}")
        value = entry.value
        if not isinstance(value, expected_type):
            logger.warning(
                "Business rule violated (unexpected type): key=%s expected=%s "
                "actual=%s",
                key,
                expected_type,
                type(value),
            )
            raise TypeCastError(
                f"The element is not of the expected type: key={key} "
                f"expected={expected_type.__name__} actual={type(value).__name__}"
            )
        return value

    @override
    async def remove(self, key: str) -> None:
        logger.debug("Removing element: key=%s", key)
        if self._find_live(key) is None:
            logger.debug("Element not found: key=%s", key)
            raise NotFoundError(f"The key does not exist or has expired: key={key}")
        del self._entries[key]
        logger.debug("Element removed: key=%s", key)

    @override
    async def set(self, key: str, value: object, ttl: timedelta | None = None) -> None:
        effective_ttl = self._resolve_ttl(key, ttl)
        logger.debug("Setting element: key=%s ttl=%s", key, effective_ttl)
        self._store(key, value, effective_ttl, replace=True)
        logger.debug("Element set: key=%s", key)

    async def _cleanup_loop(self) -> None:
        interval = self._options.cleanup_interval.total_seconds()
        while True:
            await asyncio.sleep(interval)
            try:
                self._purge_expired()
            except Exception:
                logger.exception("Cache cleanup pass failed")

    def _ensure_room(self, key: str) -> None:
        if len(self._entries) < self._options.max_items:
            return
        self._purge_expired()
        if len(self._entries) >= self._options.max_items:
            logger.warning(
                "Business rule violated (cache is full): key=%s max=%s",
                key,
                self._options.max_items,
            )
            raise OverflowError(
                f"The cache is full: max_items={self._options.max_items}"
            )

    def _find_live(self, key: str) -> InMemoryCacheEntry | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        if self._clock() >= entry.expires_at:
            del self._entries[key]
            logger.debug("Expired element discarded: key=%s", key)
            return None
        return entry

    def _purge_expired(self) -> int:
        now = self._clock()
        if now < self._next_expiry:
            logger.debug("Expired elements scan skipped: nothing can have expired")
            return 0
        expired: list[str] = []
        next_expiry = math.inf
        for key, entry in self._entries.items():
            if now >= entry.expires_at:
                expired.append(key)
            else:
                next_expiry = min(next_expiry, entry.expires_at)
        for key in expired:
            del self._entries[key]
        self._next_expiry = next_expiry
        logger.debug("Expired elements removed: count=%s", len(expired))
        return len(expired)

    def _resolve_ttl(self, key: str, ttl: timedelta | None) -> timedelta:
        effective_ttl = self._options.default_ttl if ttl is None else ttl
        if effective_ttl <= timedelta(0):
            logger.warning(
                "Business rule violated (time to live must be positive): key=%s", key
            )
            raise ValueError(f"The time to live must be positive: ttl={effective_ttl}")
        return effective_ttl

    def _store(
        self,
        key: str,
        value: object,
        ttl: timedelta,
        replace: bool = False,
    ) -> None:
        # A live element being replaced does not take a new slot.
        if not (replace and self._find_live(key) is not None):
            self._ensure_room(key)
        expires_at = self._clock() + ttl.total_seconds()
        self._entries[key] = InMemoryCacheEntry(value, expires_at)
        self._next_expiry = min(self._next_expiry, expires_at)

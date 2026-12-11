import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from types import TracebackType
from typing import Self

from nexora.cryptography import BaseCipher
from nexora.errors import ConflictError
from nexora.oauth.options.session_cleanup_options import SessionCleanupOptions
from nexora.oauth.options.session_options import SessionOptions
from nexora.oauth.repositories.sessions_repository import SessionsRepository
from nexora.oauth.services.session_service import SessionService
from nexora.persistence import Database, UnitOfWork

logger = logging.getLogger(__name__)


class SessionCleanup:
    """Background process that deletes the expired and the invalid sessions.

    Used as an asynchronous context manager, it runs a pass when it starts and then
    one every interval until it exits, so an application starts it in its lifespan.
    Each pass has its own short unit of work. A pass that fails is logged by the type
    of its error, never its message, and the next one tries again; the process and
    the start never fail because of it. Several instances can run it at the same
    time, because the deletion is idempotent.

    Args:
        database: The database of the sessions.
        cipher: The cipher of the session service.
        session_options: The options of the sessions.
        options: The settings of the process.
        clock: A function that returns the current UTC time; only for tests.
    """

    def __init__(
        self,
        database: Database,
        cipher: BaseCipher,
        session_options: SessionOptions,
        options: SessionCleanupOptions | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._database = database
        self._cipher = cipher
        self._session_options = session_options
        self._options = options or SessionCleanupOptions()
        self._clock = clock
        self._task: asyncio.Task[None] | None = None

    async def __aenter__(self) -> Self:
        if self._task is not None:
            logger.warning("Session cleanup is already started")
            raise ConflictError("The session cleanup is already started")
        await self._pass()
        self._task = asyncio.create_task(self._loop())
        logger.info("Session cleanup started: interval=%s", self._options.interval)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        # The cancellation of the task is collected here; a cancellation of the
        # caller is not hidden because gather propagates it.
        await asyncio.gather(task, return_exceptions=True)
        logger.info("Session cleanup stopped")

    async def run_once(self) -> int:
        """Run one pass and let its errors propagate.

        Returns:
            The number of sessions deleted.
        """
        async with UnitOfWork(self._database) as unit:
            service = SessionService(
                SessionsRepository(unit.session, self._clock),
                self._cipher,
                self._session_options,
                self._clock,
            )
            count = await service.delete_expired()
        if count > 0:
            logger.info("Expired sessions deleted: count=%s", count)
        return count

    async def _loop(self) -> None:
        interval = self._options.interval.total_seconds()
        while True:
            await asyncio.sleep(interval)
            await self._pass()

    async def _pass(self) -> None:
        try:
            await self.run_once()
        except Exception as error:
            logger.error("Session cleanup pass failed: %s", type(error).__name__)

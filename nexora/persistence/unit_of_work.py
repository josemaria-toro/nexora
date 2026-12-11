import logging
from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession

from nexora.persistence.database import Database

logger = logging.getLogger(__name__)


class UnitOfWork:
    """A transaction over a database, shared by the repositories that use its session.

    Used as an asynchronous context manager: it opens a session, and when the block
    ends without an error it commits, and when it ends with an error it rolls back
    and lets the error go on. In both cases it closes the session. The session is
    only available inside the block, and a unit of work cannot be entered while it is
    in use.

    Args:
        database: The database that gives the session.
    """

    def __init__(self, database: Database) -> None:
        self._database = database
        self._session: AsyncSession | None = None

    async def __aenter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("The unit of work is already in use")
        self._session = self._database.session()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        session = self.session
        try:
            if exc_type is None:
                try:
                    await session.commit()
                except BaseException:
                    await session.rollback()
                    raise
                logger.debug("Unit of work committed")
            else:
                await session.rollback()
                logger.debug("Unit of work rolled back")
        finally:
            self._session = None
            await session.close()

    @property
    def session(self) -> AsyncSession:
        """The session of the block.

        Raises:
            RuntimeError: If the unit of work is not in use.
        """
        if self._session is None:
            raise RuntimeError("The unit of work is not in use")
        return self._session

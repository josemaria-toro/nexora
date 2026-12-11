import logging
from types import TracebackType
from typing import Any, Self

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from nexora.persistence.database_options import DatabaseOptions

logger = logging.getLogger(__name__)


class Database:
    """The asynchronous engine of a database and the factory of its sessions.

    Creating it opens no connection: a wrong host fails at the first use. It is
    released with ``dispose``, or by using it in an asynchronous ``with`` block.
    Neither the errors nor the logs contain the connection string.

    Args:
        options: The options of the database.
    """

    def __init__(self, options: DatabaseOptions) -> None:
        self._engine = create_async_engine(
            options.connection_string,
            pool_pre_ping=True,
            **self._engine_arguments(options),
        )
        self._sessions = async_sessionmaker(self._engine, expire_on_commit=False)
        logger.debug(
            "Database created: backend=%s",
            make_url(options.connection_string).get_backend_name(),
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.dispose()

    @property
    def engine(self) -> AsyncEngine:
        """The asynchronous engine."""
        return self._engine

    async def dispose(self) -> None:
        """Close the connections of the engine."""
        await self._engine.dispose()
        logger.debug("Database released")

    def session(self) -> AsyncSession:
        """Create a new session.

        Returns:
            A new, independent session, whose loaded objects stay usable after a
            commit. The caller closes it.
        """
        return self._sessions()

    @staticmethod
    def _engine_arguments(options: DatabaseOptions) -> dict[str, Any]:
        arguments: dict[str, Any] = {}
        for name in ("pool_size", "max_overflow", "pool_timeout", "pool_recycle"):
            value = getattr(options, name)
            if value is not None:
                arguments[name] = value
        if options.connect_timeout is not None:
            driver = make_url(options.connection_string).drivername
            key = (
                "timeout"
                if driver.endswith(("asyncpg", "aiosqlite"))
                else ("connect_timeout")
            )
            arguments["connect_args"] = {key: options.connect_timeout}
        return arguments

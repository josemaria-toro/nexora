import logging
from typing import override

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from nexora.configuration.base_source import BaseSource
from nexora.configuration.database.settings_repository import SettingsRepository
from nexora.configuration.entry import Entry
from nexora.configuration.key_normalizer import KeyNormalizer
from nexora.errors import ConfigurationError

logger = logging.getLogger(__name__)


class DatabaseSource(BaseSource):
    """Load the table ``settings`` of a database, through its repository.

    Every row becomes an entry: the key is normalised, the value kept as text and
    ``is_secret`` marks the encrypted values. The source only reads: it never
    commits, rolls back the work of the caller or closes the session, and the rows
    it loads are detached from it. The read runs in a savepoint, so when it fails
    the session stays usable. Neither the errors nor the logs contain values or
    connection data.

    Args:
        session: The database session, which belongs to the caller.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @property
    @override
    def name(self) -> str:
        """Human-readable name of the source."""
        return "database table 'public.settings'"

    @override
    async def load(self) -> list[Entry]:
        """Read every row of the table with a single statement.

        Returns:
            One entry per row, in order of identifier.

        Raises:
            ConfigurationError: If the table cannot be read or a key cannot be
                normalised.
        """
        repository = SettingsRepository(self._session)
        entries: list[Entry] = []
        try:
            async with self._session.begin_nested():
                for row in await repository.select_all():
                    self._session.expunge(row)
                    entries.append(
                        Entry(
                            KeyNormalizer.normalize(row.key),
                            row.value,
                            row.is_secret,
                            self.name,
                        )
                    )
        except ConfigurationError:
            raise
        except SQLAlchemyError:
            message = f"The {self.name} cannot be read"
            logger.warning(message)
            raise ConfigurationError(message) from None
        logger.debug("Loaded %d entries from the %s", len(entries), self.name)
        return entries

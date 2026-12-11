import logging

from sqlalchemy import select

from nexora.configuration.database.setting_model import SettingModel
from nexora.persistence import BaseRepository

logger = logging.getLogger(__name__)


class SettingsRepository(BaseRepository[SettingModel]):
    """Repository of the settings.

    The configuration reads the settings through it, and applications can maintain
    the rows with the operations of any repository.
    """

    async def select_all(self) -> list[SettingModel]:
        """Return every setting with a single statement.

        One statement sees one snapshot of the table, so concurrent writes cannot
        make a row be skipped or returned twice, as paging could. The table of the
        settings is small, so it is loaded at once.

        Returns:
            The settings, in order of identifier.
        """
        logger.debug("Selecting all the %s rows", SettingModel.__name__)
        result = await self._session.scalars(
            select(SettingModel).order_by(SettingModel.id)
        )
        return list(result.all())

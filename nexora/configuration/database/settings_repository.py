from nexora.configuration.database.setting_model import SettingModel
from nexora.persistence import BaseRepository


class SettingsRepository(BaseRepository[SettingModel]):
    """Repository of the settings.

    The configuration reads the settings through it, and applications can maintain
    the rows with the operations of any repository.
    """

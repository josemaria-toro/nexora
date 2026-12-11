import pytest
from sqlalchemy import Boolean, String, Uuid
from sqlalchemy.ext.asyncio import AsyncSession

from nexora.configuration import SettingModel, SettingsRepository
from nexora.errors import ConflictError
from nexora.persistence import BaseModel
from tests.configuration.conftest import SETTINGS_TABLE


def test_it_is_the_table_settings_of_the_schema_public() -> None:
    assert SETTINGS_TABLE.name == "settings"
    assert SETTINGS_TABLE.schema == "public"
    assert issubclass(SettingModel, BaseModel)


def test_it_has_the_columns_of_the_guide() -> None:
    columns = SETTINGS_TABLE.c

    assert set(columns.keys()) == {
        "id",
        "key",
        "value",
        "is_secret",
        "created_at",
        "updated_at",
    }
    assert isinstance(columns.id.type, Uuid)
    assert isinstance(columns.key.type, String)
    assert isinstance(columns.value.type, String)
    assert isinstance(columns.is_secret.type, Boolean)
    assert all(column.nullable is False for column in columns)


def test_the_key_is_unique_with_the_conventional_name() -> None:
    names = {constraint.name for constraint in SETTINGS_TABLE.constraints}

    assert {"pk_settings", "uq_settings_key"} <= names


async def test_a_setting_is_not_secret_by_default(
    settings: SettingsRepository,
) -> None:
    created = await settings.insert(SettingModel(key="a", value="1"))

    assert (await settings.select(created.id)).is_secret is False


async def test_the_keys_are_unique(settings: SettingsRepository) -> None:
    await settings.insert(SettingModel(key="a", value="1"))

    with pytest.raises(ConflictError):
        await settings.insert(SettingModel(key="a", value="2"))


async def test_a_setting_is_maintained_through_the_repository(
    settings: SettingsRepository, session: AsyncSession
) -> None:
    created = await settings.insert(
        SettingModel(key="session:idleTime", value="30", is_secret=True)
    )
    session.expunge(created)

    found = await settings.select(created.id)

    assert (found.key, found.value, found.is_secret) == ("session:idleTime", "30", True)

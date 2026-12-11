import logging

import pytest

from nexora.configuration import (
    ConfigurationBuilder,
    SettingModel,
    SettingsRepository,
)
from nexora.errors import ConfigurationError
from nexora.persistence import Database, DatabaseOptions, UnitOfWork
from tests.configuration.conftest import SETTINGS_TABLE
from tests.database import BACKENDS, open_database

CONNECTION_STRING = "sqlite+aiosqlite://"


@pytest.mark.parametrize("backend", BACKENDS)
async def test_the_configuration_is_built_through_a_unit_of_work_session(
    backend: str,
) -> None:
    async with open_database(backend, "public", [SETTINGS_TABLE]) as database:
        async with UnitOfWork(database) as unit:
            await SettingsRepository(unit.session).insert(
                SettingModel(key="session:idleTime", value="30", is_secret=False)
            )

        async with UnitOfWork(database) as unit:
            provider = (
                await ConfigurationBuilder(
                    {"APP_DATABASE__CONNECTION_STRING": CONNECTION_STRING}
                )
                .add_environment_variables("APP_")
                .add_database(unit.session)
                .build()
            )

        assert provider.get_value("session:idleTime", int) == 30
        assert provider.get_value("database:connectionString") == CONNECTION_STRING


async def test_the_connection_string_is_read_from_the_first_provider() -> None:
    first = (
        await ConfigurationBuilder(
            {"APP_DATABASE__CONNECTION_STRING": CONNECTION_STRING}
        )
        .add_environment_variables("APP_")
        .build()
    )

    database = Database(DatabaseOptions(first.get_value("database:connectionString")))
    try:
        assert database.engine.url.drivername == "sqlite+aiosqlite"
    finally:
        await database.dispose()


async def test_no_part_of_a_bad_connection_string_leaks(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    secret = "postgresql://admin:topsecret@db.internal.example/payroll"

    with pytest.raises(ConfigurationError) as raised:
        DatabaseOptions(secret)

    for part in ("topsecret", "admin", "payroll", "db.internal.example"):
        assert part not in str(raised.value)
        assert part not in repr(raised.value)
        assert part not in caplog.text
    assert raised.value.__cause__ is None

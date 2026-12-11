import logging

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from nexora.configuration import (
    BaseSource,
    DatabaseSource,
    SettingModel,
    SettingsRepository,
)
from nexora.errors import ConfigurationError
from tests.configuration.conftest import SETTINGS_TABLE

SECRET = "recognisable-secret-value"


async def add(
    settings: SettingsRepository, key: str, value: str, is_secret: bool = False
) -> SettingModel:
    return await settings.insert(
        SettingModel(key=key, value=value, is_secret=is_secret)
    )


def test_it_is_a_base_source_with_a_name(session: AsyncSession) -> None:
    source = DatabaseSource(session)

    assert isinstance(source, BaseSource)
    assert source.name == "database table 'public.settings'"


async def test_it_loads_the_rows_with_normalised_keys(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    await add(settings, "Session:IDLE_TIME", "30")
    await add(settings, "apiKey", "encrypted-text", is_secret=True)

    entries = await DatabaseSource(session).load()

    by_key = {entry.key: entry for entry in entries}
    assert set(by_key) == {"session:idleTime", "apiKey"}
    assert by_key["session:idleTime"].value == "30"
    assert by_key["session:idleTime"].is_encrypted is False
    assert by_key["apiKey"].is_encrypted is True
    assert by_key["apiKey"].source == "database table 'public.settings'"


async def test_it_loads_more_rows_than_one_page(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    for number in range(250):
        await add(settings, f"item:n{number:03}", str(number))

    entries = await DatabaseSource(session).load()

    assert len(entries) == 250
    assert len({entry.key for entry in entries}) == 250


async def test_it_loads_exactly_one_full_page(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    for number in range(100):
        await add(settings, f"item:n{number:03}", str(number))

    assert len(await DatabaseSource(session).load()) == 100


async def test_an_empty_table_gives_no_entries(session: AsyncSession) -> None:
    assert await DatabaseSource(session).load() == []


async def test_it_does_not_commit(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    await add(settings, "a", "1")

    await DatabaseSource(session).load()
    await session.rollback()

    assert await DatabaseSource(session).load() == []


async def test_it_keeps_the_work_of_the_caller_pending(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    await add(settings, "a", "1")

    entries = await DatabaseSource(session).load()

    assert [entry.key for entry in entries] == ["a"]
    assert session.in_transaction()


async def test_it_detaches_the_rows_it_loads(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    created = await add(settings, "a", "1")
    await session.commit()

    await DatabaseSource(session).load()

    assert created not in session


async def test_it_does_not_close_the_session(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    await add(settings, "a", "1")

    await DatabaseSource(session).load()

    assert (await session.execute(text("SELECT 1"))).scalar() == 1


async def test_a_missing_table_is_a_configuration_error_and_the_session_survives(
    engine: AsyncEngine, session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(
            lambda sync: SETTINGS_TABLE.metadata.drop_all(sync, tables=[SETTINGS_TABLE])
        )
    caplog.set_level(logging.DEBUG)

    with pytest.raises(ConfigurationError) as error:
        await DatabaseSource(session).load()

    assert str(error.value) == "The database table 'public.settings' cannot be read"
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__ is True
    assert (await session.execute(text("SELECT 1"))).scalar() == 1
    assert [r for r in caplog.records if r.levelno == logging.WARNING]


async def test_a_key_that_cannot_be_normalised_is_a_configuration_error(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    await add(settings, "section:::", "1")

    with pytest.raises(ConfigurationError):
        await DatabaseSource(session).load()


async def test_no_value_reaches_the_logs(
    session: AsyncSession,
    settings: SettingsRepository,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await add(settings, "api:key", SECRET, is_secret=True)
    caplog.set_level(logging.DEBUG)

    await DatabaseSource(session).load()

    assert SECRET not in caplog.text
    assert "Loaded 1 entries" in caplog.text


async def test_it_reads_the_table_with_a_single_select(
    engine: AsyncEngine, session: AsyncSession, settings: SettingsRepository
) -> None:
    for number in range(250):
        await add(settings, f"item:n{number:03}", str(number))
    statements: list[str] = []

    def record(
        connection: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        entries = await DatabaseSource(session).load()
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)

    selects = [s for s in statements if s.lstrip().upper().startswith("SELECT")]
    assert len(entries) == 250
    assert len(selects) == 1
    assert "count(" not in selects[0].lower()
    assert "offset" not in selects[0].lower()

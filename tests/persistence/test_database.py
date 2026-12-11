import logging

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from nexora.persistence import Database, DatabaseOptions
from tests.persistence.models import OrdersRepository, order

SECRET_URL = "postgresql+asyncpg://admin:topsecret@db.internal.example/payroll"


def closed_counter(database: Database) -> list[int]:
    """Count the connections that the engine closes."""
    closed: list[int] = []

    @event.listens_for(database.engine.sync_engine, "close")
    def _closed(_connection: object, _record: object) -> None:
        closed.append(1)

    return closed


async def test_the_engine_is_exposed(database: Database) -> None:
    assert isinstance(database.engine, AsyncEngine)


async def test_every_request_gives_a_new_session(database: Database) -> None:
    first, second = database.session(), database.session()
    try:
        assert first is not second
        assert isinstance(first, AsyncSession)
        assert first.bind is second.bind is database.engine
    finally:
        await first.close()
        await second.close()


async def test_the_objects_are_usable_after_a_commit(database: Database) -> None:
    async with database.session() as session:
        created = await OrdersRepository(session).insert(order("A-1"))
        await session.commit()

        assert created.reference == "A-1"


async def test_what_one_session_commits_another_reads(database: Database) -> None:
    async with database.session() as writer:
        created = await OrdersRepository(writer).insert(order("A-1"))
        await writer.commit()
    async with database.session() as reader:
        assert (await OrdersRepository(reader).select(created.id)).reference == "A-1"


async def test_dispose_closes_the_connections() -> None:
    database = Database(DatabaseOptions("sqlite+aiosqlite://"))
    closed = closed_counter(database)
    async with database.session() as session:
        await session.execute(text("SELECT 1"))

    await database.dispose()

    assert closed


async def test_the_context_manager_disposes_the_database() -> None:
    database = Database(DatabaseOptions("sqlite+aiosqlite://"))
    closed = closed_counter(database)

    async with database as entered:
        assert entered is database
        async with database.session() as session:
            await session.execute(text("SELECT 1"))

    assert closed


async def test_the_context_manager_disposes_it_when_the_block_fails() -> None:
    database = Database(DatabaseOptions("sqlite+aiosqlite://"))
    closed = closed_counter(database)

    with pytest.raises(ValueError, match="boom"):
        async with database:
            async with database.session() as session:
                await session.execute(text("SELECT 1"))
            raise ValueError("boom")

    assert closed


async def test_nothing_of_the_connection_string_reaches_the_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)

    database = Database(DatabaseOptions(SECRET_URL))
    await database.dispose()

    assert "Database created: backend=postgresql" in caplog.text
    for part in ("topsecret", "admin", "payroll", "db.internal.example"):
        assert part not in caplog.text
        assert part not in repr(database)

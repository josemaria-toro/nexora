import os
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import Table, event, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import StaticPool

from nexora.persistence import Database, DatabaseOptions

POSTGRES_URL = "TEST_POSTGRES_URL"
BACKENDS = [
    "sqlite",
    pytest.param("postgresql", marks=pytest.mark.integration),
]


def prepare_sqlite(engine: AsyncEngine, schema: str) -> AsyncEngine:
    """Prepare an engine on SQLite in memory so that it simulates a schema.

    SQLite has no schemas, so an in-memory database is attached under the name of
    the schema. The transactions are owned by SQLAlchemy so that savepoints work.
    It must be called before the engine is used.
    """

    @event.listens_for(engine.sync_engine, "connect")
    def _connect(connection: object, _record: object) -> None:
        connection.isolation_level = None  # type: ignore[attr-defined]
        cursor = connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute(f"ATTACH DATABASE ':memory:' AS {schema}")
        cursor.close()

    @event.listens_for(engine.sync_engine, "begin")
    def _begin(connection: object) -> None:
        connection.exec_driver_sql("BEGIN")  # type: ignore[attr-defined]

    return engine


def sqlite_engine(schema: str) -> AsyncEngine:
    """Create an engine on SQLite in memory that simulates a schema."""
    return prepare_sqlite(
        create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool), schema
    )


@asynccontextmanager
async def open_engine(
    backend: str, schema: str, tables: Sequence[Table]
) -> AsyncIterator[AsyncEngine]:
    """Give an engine of a backend with the tables created, and drop them after.

    The PostgreSQL backend is skipped when ``TEST_POSTGRES_URL`` is not set.
    """
    if backend == "sqlite":
        created = sqlite_engine(schema)
    else:
        url = os.environ.get(POSTGRES_URL)
        if not url:
            pytest.skip(f"{POSTGRES_URL} is not set")
        created = create_async_engine(url)
    async with created.begin() as connection:
        if backend == "postgresql":
            await connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        await connection.run_sync(
            lambda sync: tables[0].metadata.create_all(sync, tables=list(tables))
        )
    try:
        yield created
    finally:
        async with created.begin() as connection:
            await connection.run_sync(
                lambda sync: tables[0].metadata.drop_all(sync, tables=list(tables))
            )
        await created.dispose()


@asynccontextmanager
async def open_database(
    backend: str, schema: str, tables: Sequence[Table]
) -> AsyncIterator[Database]:
    """Give a database of a backend with the tables created, and drop them after.

    The PostgreSQL backend is skipped when ``TEST_POSTGRES_URL`` is not set.
    """
    if backend == "sqlite":
        created = Database(DatabaseOptions("sqlite+aiosqlite://"))
        prepare_sqlite(created.engine, schema)
    else:
        url = os.environ.get(POSTGRES_URL)
        if not url:
            pytest.skip(f"{POSTGRES_URL} is not set")
        created = Database(DatabaseOptions(url))
    async with created.engine.begin() as connection:
        if backend == "postgresql":
            await connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        await connection.run_sync(
            lambda sync: tables[0].metadata.create_all(sync, tables=list(tables))
        )
    try:
        yield created
    finally:
        async with created.engine.begin() as connection:
            await connection.run_sync(
                lambda sync: tables[0].metadata.drop_all(sync, tables=list(tables))
            )
        await created.dispose()
